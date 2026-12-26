"""Convert downloaded filings locally; retain structured documents for chunking."""

import argparse
import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent
Render = Callable[[Path], tuple[str, dict[str, Any]]]
PIPELINE_VERSION = 1


def write_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def source_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError("Manifest paths must stay inside the downloads directory")
    if path.suffix.lower() not in {".htm", ".html"}:
        raise ValueError(f"Expected HTML filing: {relative}")
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def convert_filings(
    downloads: Path,
    output: Path,
    render: Render,
    *,
    converter_version: str,
    accession: str | None = None,
    limit: int | None = None,
    force: bool = False,
) -> dict[str, Any]:
    manifest = json.loads((downloads / "manifest.json").read_text(encoding="utf-8"))
    filings = manifest["filings"]
    seen = set()
    for filing in filings:
        for field in (
            "accession_number",
            "local_path",
            "ticker",
            "form",
            "filing_date",
            "source_url",
        ):
            if not isinstance(filing.get(field), str) or not filing[field].strip():
                raise ValueError(f"Missing or invalid manifest field: {field}")
        if filing["accession_number"] in seen:
            raise ValueError("Duplicate accession number in download manifest")
        seen.add(filing["accession_number"])
    selected = [
        filing
        for filing in filings
        if accession is None or filing["accession_number"] == accession
    ]
    if not selected:
        raise ValueError("No matching filings in the download manifest")
    if limit is not None:
        if limit < 1:
            raise ValueError("Limit must be positive")
        selected = selected[:limit]
    output.mkdir(parents=True, exist_ok=True)
    index_path = output / "manifest.json"
    prior = (
        json.loads(index_path.read_text(encoding="utf-8"))
        if index_path.exists()
        else {"filings": []}
    )
    records = {
        item["accession_number"]: item
        for item in prior["filings"]
        if item["accession_number"] in seen
    }
    converted = skipped = 0
    for filing in selected:
        source = source_path(downloads, filing["local_path"])
        relative = source.relative_to(downloads.resolve())
        markdown_path = relative.with_suffix(".md")
        document_path = relative.with_suffix(".docling.json")
        markdown_file, document_file = output / markdown_path, output / document_path
        fingerprint = {
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "converter_version": converter_version,
            "pipeline_version": PIPELINE_VERSION,
        }
        previous = records.get(filing["accession_number"], {})
        reusable = (
            all(previous.get(key) == value for key, value in fingerprint.items())
            and markdown_file.is_file()
            and markdown_file.stat().st_size > 0
            and document_file.is_file()
            and document_file.stat().st_size > 0
        )
        if reusable and not force:
            record = {**previous, **filing}
            skipped += 1
            print(
                f"Skipped {filing['ticker']} {filing['accession_number']} (unchanged)",
                flush=True,
            )
        else:
            print(
                f"Converting {filing['ticker']} {filing['accession_number']}…",
                flush=True,
            )
            markdown, document = render(source)
            if not markdown.strip():
                raise ValueError(f"Conversion produced empty Markdown: {relative}")
            markdown_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = markdown_file.with_suffix(".md.tmp")
            temporary.write_text(markdown, encoding="utf-8")
            write_json(document_file, document)
            temporary.replace(markdown_file)
            record = {
                **filing,
                **fingerprint,
                "markdown_path": markdown_path.as_posix(),
                "document_path": document_path.as_posix(),
                "converted_at_utc": datetime.now(UTC).isoformat(),
                "table_count": len(document.get("tables", [])),
            }
            converted += 1
        records[filing["accession_number"]] = record
        # Save each completed filing so an interrupted batch can resume.
        write_json(
            index_path,
            {
                "source": manifest.get("source", "SEC EDGAR"),
                "generated_at_utc": datetime.now(UTC).isoformat(),
                "converted_count": len(records),
                "filings": list(records.values()),
            },
        )
    return {"converted": converted, "skipped": skipped, "total": len(records)}


def build_renderer() -> Render:
    from docling.datamodel.backend_options import HTMLBackendOptions
    from docling.datamodel.base_models import ConversionStatus, InputFormat
    from docling.document_converter import DocumentConverter, HTMLFormatOption

    # SEC HTML contains inline XBRL; Docling detects it as XML_XBRL but
    # still reads its HTML body without taxonomy downloads or XBRL extras.
    converter = DocumentConverter(
        allowed_formats=[InputFormat.HTML, InputFormat.XML_XBRL],
        format_options={
            InputFormat.HTML: HTMLFormatOption(
                backend_options=HTMLBackendOptions(
                    fetch_images=False, render_page=False
                ),
            )
        },
    )

    def render(source: Path) -> tuple[str, dict[str, Any]]:
        result = converter.convert(source)
        if result.status != ConversionStatus.SUCCESS:
            raise ValueError(
                f"HTML conversion did not complete successfully: {source.name}"
            )
        return result.document.export_to_markdown(), result.document.export_to_dict()

    return render


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--accession", help="Convert one filing by accession number")
    target.add_argument(
        "--all", action="store_true", help="Select all downloaded filings"
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Limit the selected filings; use 1 for the first inspection",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate selected output even if unchanged",
    )
    parser.add_argument("--downloads", type=Path, default=DATA_DIR / "downloads")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "markdown")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    result = convert_filings(
        args.downloads,
        args.output,
        build_renderer(),
        converter_version=version("docling-slim"),
        accession=args.accession,
        limit=args.limit,
        force=args.force,
    )
    print(
        f"Converted {result['converted']}; skipped {result['skipped']}; manifest contains {result['total']} filings."
    )
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
