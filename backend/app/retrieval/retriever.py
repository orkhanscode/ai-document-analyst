import asyncio
import re
from uuid import UUID

from openai import AsyncOpenAI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import settings
from app.database.models import DocumentChunk, SourceDocument
from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.types import Passage, SearchFilters

STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "what",
        "which",
        "how",
        "did",
        "does",
        "do",
        "is",
        "are",
        "was",
        "were",
        "of",
        "for",
        "to",
        "in",
        "on",
        "and",
        "or",
        "with",
        "from",
        "about",
        "please",
        "tell",
        "me",
        "compare",
        "across",
        "company",
        "filing",
        "filings",
    ]
)


def keywords(query: str) -> str:
    terms = list(
        dict.fromkeys(
            word
            for word in re.findall(r"[a-z0-9]+", query.lower())
            if word not in STOP_WORDS
        )
    )
    return " | ".join(terms[:10])


def filters_for(filters: SearchFilters) -> list:
    clauses = []
    if filters.ticker:
        clauses.append(SourceDocument.ticker == filters.ticker.upper())
    if filters.form:
        clauses.append(SourceDocument.form == filters.form.upper())
    if filters.fiscal_years:
        clauses.append(SourceDocument.fiscal_year.in_(filters.fiscal_years))
    return clauses


class DocumentRetriever:
    def __init__(self, sessions: async_sessionmaker, client: AsyncOpenAI):
        self.sessions, self.client = sessions, client

    async def search(self, query: str, filters: SearchFilters) -> list[Passage]:
        response = await self.client.embeddings.create(
            model=settings.openai_embedding_model,
            input=query,
            dimensions=settings.openai_embedding_dimensions,
        )
        vector = response.data[0].embedding
        if len(vector) != settings.openai_embedding_dimensions:
            raise ValueError("Unexpected embedding dimensions")
        base = (
            select(DocumentChunk.id)
            .join(SourceDocument, SourceDocument.id == DocumentChunk.source_document_id)
            .where(*filters_for(filters))
        )
        semantic = (
            base.where(DocumentChunk.embedding.is_not(None))
            .order_by(DocumentChunk.embedding.cosine_distance(vector), DocumentChunk.id)
            .limit(settings.retrieval_candidate_k)
        )
        words = keywords(query)
        lexical_query = func.to_tsquery("english", words)
        lexical = (
            base.where(DocumentChunk.search_vector.op("@@")(lexical_query))
            .order_by(
                func.ts_rank_cd(DocumentChunk.search_vector, lexical_query).desc(),
                DocumentChunk.id,
            )
            .limit(settings.retrieval_candidate_k)
        )

        async def ranked(statement):
            async with self.sessions() as session:
                return list((await session.scalars(statement)).all())

        semantic_ids, lexical_ids = (
            await asyncio.gather(ranked(semantic), ranked(lexical))
            if words
            else (await ranked(semantic), [])
        )
        ids = reciprocal_rank_fusion([semantic_ids, lexical_ids])[
            : settings.retrieval_top_k
        ]
        return await self.read(ids)

    async def read(self, ids: list[UUID]) -> list[Passage]:
        if not ids:
            return []
        async with self.sessions() as session:
            rows = (
                await session.execute(
                    select(DocumentChunk, SourceDocument)
                    .join(
                        SourceDocument,
                        SourceDocument.id == DocumentChunk.source_document_id,
                    )
                    .where(DocumentChunk.id.in_(ids[:20]))
                )
            ).all()
        by_id = {
            chunk.id: Passage(
                chunk_id=chunk.id,
                text=chunk.text,
                ticker=document.ticker,
                form=document.form,
                filing_date=document.filing_date.isoformat(),
                fiscal_year=document.fiscal_year,
                source_url=document.source_url,
                metadata=chunk.chunk_metadata,
            )
            for chunk, document in rows
        }
        return [by_id[chunk_id] for chunk_id in ids if chunk_id in by_id]

    async def neighbors(self, chunk_id: UUID, radius: int = 1) -> list[Passage]:
        async with self.sessions() as session:
            chunk = await session.get(DocumentChunk, chunk_id)
            if chunk is None:
                return []
            ids = list(
                (
                    await session.scalars(
                        select(DocumentChunk.id)
                        .where(
                            DocumentChunk.source_document_id
                            == chunk.source_document_id,
                            DocumentChunk.chunk_index.between(
                                chunk.chunk_index - radius, chunk.chunk_index + radius
                            ),
                        )
                        .order_by(DocumentChunk.chunk_index)
                    )
                ).all()
            )
        return await self.read(ids)
