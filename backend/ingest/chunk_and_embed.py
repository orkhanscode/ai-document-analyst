"""Prepare bounded chunks locally; --upload explicitly enables API calls and DB writes."""

import argparse
import asyncio
import hashlib
import json
from datetime import date
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from ingest.chunking import PIPELINE_VERSION, build_chunks

DATA = Path(__file__).resolve().parents[2] / "data"
NAMES = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "NVDA": "NVIDIA",
    "AMZN": "Amazon",
    "GOOGL": "Alphabet",
}


def local_input(base: Path, relative: str) -> Path:
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError("Manifest path escapes its data directory")
    return path


async def upload(filing, chunks, tables, source_hash, replace):
    from app.config import settings
    from app.database.models import DocumentChunk, DocumentTable, SourceDocument
    from openai import AsyncOpenAI
    from sqlalchemy import delete, select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(settings.sqlalchemy_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    document_id = uuid5(NAMESPACE_URL, filing["accession_number"])
    try:
        async with sessions() as session:
            existing = await session.scalar(
                select(SourceDocument).where(
                    SourceDocument.accession_number == filing["accession_number"]
                )
            )
            if existing is not None:
                document_id = existing.id
                prior = await session.scalar(
                    select(DocumentChunk)
                    .where(DocumentChunk.source_document_id == document_id)
                    .limit(1)
                )
                if (
                    prior
                    and existing.source_sha256 == source_hash
                    and prior.chunk_metadata.get("pipeline_version") == PIPELINE_VERSION
                ):
                    print("  Already ingested; skipped", flush=True)
                    return
                if prior and not replace:
                    raise ValueError(
                        "Existing chunks differ; review before using --replace"
                    )
        vectors = []
        async with AsyncOpenAI(
            api_key=settings.openai_api_key, timeout=60, max_retries=2
        ) as client:
            for start in range(0, len(chunks), 64):
                response = await client.embeddings.create(
                    model=settings.openai_embedding_model,
                    input=[chunk["text"] for chunk in chunks[start : start + 64]],
                    dimensions=settings.openai_embedding_dimensions,
                )
                ordered = sorted(response.data, key=lambda item: item.index)
                if len(ordered) != len(chunks[start : start + 64]) or any(
                    len(item.embedding) != settings.openai_embedding_dimensions
                    for item in ordered
                ):
                    raise ValueError(
                        "Embedding response has incorrect count or dimensions"
                    )
                vectors.extend(item.embedding for item in ordered)
        report_date = (
            date.fromisoformat(filing["report_date"])
            if filing.get("report_date")
            else None
        )
        async with sessions() as session, session.begin():
            # The advisory lock also serializes separate ingestion processes.
            from sqlalchemy import text

            await session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                {"key": filing["accession_number"]},
            )
            existing = await session.scalar(
                select(SourceDocument).where(
                    SourceDocument.accession_number == filing["accession_number"]
                )
            )
            if existing is not None:
                document_id = existing.id
                prior = await session.scalar(
                    select(DocumentChunk)
                    .where(DocumentChunk.source_document_id == document_id)
                    .limit(1)
                )
                if (
                    prior
                    and existing.source_sha256 == source_hash
                    and prior.chunk_metadata.get("pipeline_version") == PIPELINE_VERSION
                ):
                    return
                if prior and not replace:
                    raise ValueError(
                        "Another ingestion completed; refusing to overwrite"
                    )
                await session.execute(
                    delete(DocumentChunk).where(
                        DocumentChunk.source_document_id == document_id
                    )
                )
                await session.execute(
                    delete(DocumentTable).where(
                        DocumentTable.source_document_id == document_id
                    )
                )
                document = existing
            else:
                document = SourceDocument(id=document_id)
                session.add(document)
            for key, value in {
                "ticker": filing["ticker"],
                "company_name": NAMES.get(filing["ticker"], filing["ticker"]),
                "form": filing["form"],
                "filing_date": date.fromisoformat(filing["filing_date"]),
                "report_date": report_date,
                "fiscal_year": report_date.year if report_date else None,
                "source_sha256": source_hash,
                "source_url": filing["source_url"],
                "accession_number": filing["accession_number"],
                "markdown_content": local_input(
                    DATA / "markdown", filing["markdown_path"]
                ).read_text(),
            }.items():
                setattr(document, key, value)
            await session.flush()
            table_ids = {}
            for table in tables:
                table_id = uuid5(
                    document_id, f"table:{source_hash}:{table['table_index']}"
                )
                table_ids[table["table_index"]] = str(table_id)
                session.add(
                    DocumentTable(
                        id=table_id,
                        source_document_id=document_id,
                        table_index=table["table_index"],
                        title=table.get("title"),
                        units=table.get("units"),
                        markdown=table["markdown"],
                        table_data=table,
                        source_html_hash=source_hash,
                    )
                )
            for chunk, vector in zip(chunks, vectors, strict=True):
                metadata = {
                    **chunk["chunk_metadata"],
                    "fiscal_year": report_date.year if report_date else None,
                }
                if "table_index" in metadata:
                    metadata["table_id"] = table_ids[metadata["table_index"]]
                chunk_id = uuid5(
                    document_id,
                    f"{chunk['chunk_index']}:{hashlib.sha256(chunk['text'].encode()).hexdigest()}",
                )
                session.add(
                    DocumentChunk(
                        id=chunk_id,
                        source_document_id=document_id,
                        chunk_index=chunk["chunk_index"],
                        text=chunk["text"],
                        token_count=chunk["token_count"],
                        embedding=vector,
                        chunk_metadata=metadata,
                    )
                )
        print(f"  Stored {len(chunks)} embedded chunks", flush=True)
    finally:
        await engine.dispose()


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--all", action="store_true", help="Select all converted filings"
    )
    parser.add_argument("--accession")
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--dry-run", action="store_true", help="Local output only (also the default)"
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="Create paid embeddings and store them in Supabase",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace changed chunks; cited chunks remain protected by foreign keys",
    )
    args = parser.parse_args()
    if args.dry_run and args.upload:
        parser.error("Choose either --dry-run or --upload")
    if not args.all and not args.accession:
        parser.error("Choose --all or --accession")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    filings = json.loads((DATA / "markdown/manifest.json").read_text())["filings"]
    filings = [
        filing
        for filing in filings
        if not args.accession or filing["accession_number"] == args.accession
    ]
    if not filings:
        parser.error("No matching filing")
    for filing in filings[: args.limit]:
        document = json.loads(
            local_input(DATA / "markdown", filing["document_path"]).read_text()
        )
        table_file = (
            DATA / "tables" / Path(filing["local_path"]).with_suffix(".tables.json")
        )
        if not table_file.is_file():
            raise ValueError("Run ingest.extract_tables first")
        table_payload = json.loads(table_file.read_text())
        source_hash = hashlib.sha256(
            local_input(DATA / "downloads", filing["local_path"]).read_bytes()
        ).hexdigest()
        if (
            source_hash != filing["source_sha256"]
            or source_hash != table_payload["source_sha256"]
        ):
            raise ValueError(
                "Converted artifacts do not match the current HTML; reconvert first"
            )
        chunks, tables = build_chunks(document, table_payload["tables"], filing)
        if not chunks:
            raise ValueError("No chunks were generated")
        output = (
            DATA / "chunks" / Path(filing["local_path"]).with_suffix(".chunks.json")
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(
                {"filing": filing, "chunks": chunks, "table_count": len(tables)},
                ensure_ascii=False,
            )
        )
        print(
            f"{filing['ticker']}: {len(chunks)} chunks, max {max(chunk['token_count'] for chunk in chunks)} tokens, {len(tables)} tables",
            flush=True,
        )
        if args.upload:
            await upload(filing, chunks, tables, source_hash, args.replace)
    if not args.upload:
        print("Dry run complete: no OpenAI calls or database writes.")


if __name__ == "__main__":
    asyncio.run(main())
