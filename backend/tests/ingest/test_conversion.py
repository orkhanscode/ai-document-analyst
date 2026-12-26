import json
from pathlib import Path
from unittest.mock import Mock

import pytest


@pytest.fixture
def pipeline(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3]))
    from data.convert_to_markdown import convert_filings

    downloads = tmp_path / "downloads"
    (downloads / "2025").mkdir(parents=True)
    filings = []
    for index in range(2):
        relative = f"2025/filing-{index}.htm"
        (downloads / relative).write_text("<h1>Annual report</h1>")
        filings.append(
            {
                "accession_number": str(index),
                "local_path": relative,
                "ticker": "AAPL",
                "form": "10-K",
                "filing_date": "2025-10-31",
                "source_url": "https://example.com/filing",
                "report_date": "2025-09-27",
            }
        )
    (downloads / "manifest.json").write_text(json.dumps({"filings": filings}))
    return convert_filings, downloads, tmp_path / "markdown", filings


def test_conversion_preserves_metadata_and_structured_tables(pipeline):
    convert, downloads, output, _ = pipeline
    render = Mock(
        return_value=(
            "# Annual report\n\n| Year | Amount |\n| --- | --- |\n| 2025 | 42 |",
            {"tables": [{"data": "table"}]},
        )
    )
    assert (
        convert(downloads, output, render, converter_version="test", limit=1)[
            "converted"
        ]
        == 1
    )
    entry = json.loads((output / "manifest.json").read_text())["filings"][0]
    assert entry["report_date"] == "2025-09-27"
    assert entry["table_count"] == 1
    assert (output / entry["markdown_path"]).read_text().startswith("# Annual report")
    assert json.loads((output / entry["document_path"]).read_text())["tables"]


def test_reruns_skip_completed_files_and_merge_manifest(pipeline):
    convert, downloads, output, _ = pipeline
    render = Mock(return_value=("# Report", {"tables": []}))
    convert(downloads, output, render, converter_version="test", accession="0")
    result = convert(downloads, output, render, converter_version="test")
    assert result == {"converted": 1, "skipped": 1, "total": 2}
    assert render.call_count == 2


@pytest.mark.parametrize("change", ["source", "version", "missing-output", "force"])
def test_changed_or_missing_artifacts_are_regenerated(pipeline, change):
    convert, downloads, output, _ = pipeline
    render = Mock(return_value=("# Report", {"tables": []}))
    convert(downloads, output, render, converter_version="v1", limit=1)
    if change == "source":
        (downloads / "2025/filing-0.htm").write_text("<h1>Updated report</h1>")
    if change == "missing-output":
        (output / "2025/filing-0.docling.json").unlink()
    result = convert(
        downloads,
        output,
        render,
        converter_version="v2" if change == "version" else "v1",
        limit=1,
        force=change == "force",
    )
    assert result["converted"] == 1


def test_empty_conversion_does_not_mark_filing_completed(pipeline):
    convert, downloads, output, _ = pipeline
    with pytest.raises(ValueError, match="empty Markdown"):
        convert(
            downloads,
            output,
            Mock(return_value=(" ", {})),
            converter_version="test",
            limit=1,
        )
    assert not (output / "manifest.json").exists()


def test_manifest_cannot_escape_download_directory(pipeline):
    convert, downloads, output, filings = pipeline
    filings[0]["local_path"] = "../../private.htm"
    (downloads / "manifest.json").write_text(json.dumps({"filings": filings}))
    render = Mock()
    with pytest.raises(ValueError, match="inside the downloads"):
        convert(downloads, output, render, converter_version="test", limit=1)
    render.assert_not_called()
