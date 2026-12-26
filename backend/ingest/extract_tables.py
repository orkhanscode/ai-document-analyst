"""Run from backend: uv run --extra ingest python -m ingest.extract_tables."""

import hashlib
import json
from pathlib import Path

from ingest.sec_tables import extract_sec_tables

DATA = Path(__file__).resolve().parents[2] / "data"


def main() -> None:
    downloads, output = DATA / "downloads", DATA / "tables"
    manifest = json.loads((downloads / "manifest.json").read_text())
    results = []
    for filing in manifest["filings"]:
        source = (downloads / filing["local_path"]).resolve()
        if not source.is_relative_to(downloads.resolve()):
            raise ValueError("Manifest path escapes downloads")
        html = source.read_text(encoding="utf-8-sig")
        tables, counts = extract_sec_tables(html)
        relative = Path(filing["local_path"]).with_suffix(".tables.json")
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "filing": filing,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "tables": tables,
            "inspection": counts,
        }
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        target.with_suffix(".md").write_text(
            "\n\n".join(
                f"## {table['title'] or 'Financial table ' + str(table['table_index'] + 1)}\n\n{table['units'] or ''}\n\n{table['markdown']}"
                for table in tables
            )
        )
        results.append(
            {
                **filing,
                "tables_path": relative.as_posix(),
                "table_count": len(tables),
                **counts,
            }
        )
        print(
            f"{filing['ticker']}: {len(tables)} normalized tables; {counts['ambiguous_rows']} ambiguous rows left for review",
            flush=True,
        )
    (output / "manifest.json").write_text(
        json.dumps({"filings": results}, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
