import re

import tiktoken

from ingest.sec_tables import markdown

PIPELINE_VERSION = 1


def build_chunks(
    document: dict, tables: list[dict], filing: dict
) -> tuple[list[dict], list[dict]]:
    encoder = tiktoken.get_encoding("cl100k_base")
    prefix = f"{filing['ticker']} {filing['form']} reporting period {filing.get('report_date', 'unknown')}"
    chunks, section, pending = [], None, []

    def append(text: str, metadata: dict):
        tokens = encoder.encode(prefix + "\n\n" + text, disallowed_special=())
        start = 0
        while start < len(tokens):
            end = min(start + 512, len(tokens))
            while end > start:
                try:
                    content = encoder.decode(tokens[start:end], errors="strict")
                    break
                except UnicodeDecodeError:
                    end -= 1
            if end == start:
                raise ValueError("Could not split text at a Unicode boundary")
            chunks.append(
                {
                    "text": content,
                    "token_count": end - start,
                    "chunk_metadata": {
                        "pipeline_version": PIPELINE_VERSION,
                        "section": section,
                        "page": None,
                        **metadata,
                    },
                }
            )
            start = end

    def flush():
        if pending:
            append("\n\n".join(pending), {"chunk_kind": "narrative"})
            pending.clear()

    def visit(ref: str):
        nonlocal section
        parts = ref.removeprefix("#/").split("/")
        node = document
        for part in parts:
            node = node[int(part)] if isinstance(node, list) else node[part]
        if parts[0] in {"tables", "pictures"}:
            return
        text = node.get("text", "").strip()
        if node.get("content_layer") != "furniture" and text:
            if node.get("label") in {"section_header", "title"}:
                flush()
                section = text[:250]
            if (
                pending
                and len(
                    encoder.encode(
                        prefix + "\n\n" + "\n\n".join([*pending, text]),
                        disallowed_special=(),
                    )
                )
                > 500
            ):
                flush()
            pending.append(text)
        for child in node.get("children", []):
            visit(child["$ref"])

    visit("#/body")
    flush()
    safe_tables = []
    for table in tables:
        # Multi-level headers can put several independent figures into one cell.
        # Exclude those rows until a human reviews the layout.
        rows = [
            row
            for row in table["rows"]
            if all(
                len(re.findall(r"\d[\d,]*(?:\.\d+)?", value)) <= 1
                for value in row["values"]
            )
        ]
        if not rows:
            continue
        safe = {**table, "rows": rows, "markdown": markdown(table["columns"], rows)}
        safe_tables.append(safe)
        for row in rows:
            text = (
                f"{table.get('title') or 'Financial table'}\n{table.get('units') or 'Units not provided'}\n"
                + markdown(table["columns"], [row])
            )
            if len(encoder.encode(prefix + "\n\n" + text, disallowed_special=())) > 512:
                continue  # Do not sever financial row/header associations.
            append(
                text,
                {
                    "chunk_kind": "table_row",
                    "section": table.get("title"),
                    "table_index": table["table_index"],
                    "row_label": row["label"],
                    "source_table_index": table["source_table_index"],
                },
            )
    for index, chunk in enumerate(chunks):
        chunk["chunk_index"] = index
    return chunks, safe_tables
