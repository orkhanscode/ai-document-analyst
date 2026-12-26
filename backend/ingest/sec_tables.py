"""Conservative normalization of SEC tables with explicit year columns."""

import re
import warnings
from typing import Any

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def is_period(text: str) -> bool:
    return len(text) <= 60 and len(YEAR.findall(text)) == 1


def clean(text: str) -> str:
    return " ".join(text.split())


def grid_rows(table):
    rows, occupied = [], {}
    for row_index, row in enumerate(table.find_all("tr")):
        if row.find_parent("table") is not table:
            continue
        cells, column = [], 0
        for cell in row.find_all(["td", "th"], recursive=False):
            while (row_index, column) in occupied:
                column += 1
            width, height = int(cell.get("colspan", 1)), int(cell.get("rowspan", 1))
            item = {
                "start": column,
                "end": column + width,
                "text": clean(cell.get_text(" ", strip=True)),
                "node": cell,
            }
            for offset in range(height):
                for col in range(column, column + width):
                    occupied[row_index + offset, col] = item
            cells.append(item)
            column += width
        # Include row-spanning cells, once per original cell.
        for (r, _), cell in occupied.items():
            if r == row_index and all(cell is not existing for existing in cells):
                cells.append(cell)
        rows.append(sorted(cells, key=lambda cell: cell["start"]))
    return rows


def context(table) -> tuple[str | None, str | None]:
    snippets = []
    for node in table.find_all_previous(["h1", "h2", "h3", "p", "div"], limit=60):
        text = clean(node.get_text(" ", strip=True))
        if (
            node.find_parent("table") is None
            and 5 < len(text) < 220
            and text not in snippets
        ):
            snippets.append(text)
        if len(snippets) == 6:
            break
    units = next(
        (
            text
            for text in snippets
            if re.search(r"in (?:millions|billions|thousands)", text, re.IGNORECASE)
        ),
        None,
    )
    title = next(
        (
            text
            for text in snippets
            if re.search(
                r"(?:statements? of|balance sheets?|net sales|revenues?)",
                text,
                re.IGNORECASE,
            )
            and text != units
        ),
        None,
    )
    return title, units


def markdown(columns: list[str], rows: list[dict]) -> str:
    def line(values):
        return "| " + " | ".join(value.replace("|", "\\|") for value in values) + " |"

    return "\n".join(
        [
            line(["Line item", *columns]),
            line(["---"] * (len(columns) + 1)),
            *[line([row["label"], *row["values"]]) for row in rows],
        ]
    )


def extract_sec_tables(html: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    tables, counts = (
        [],
        {"source_tables": 0, "without_year_headers": 0, "ambiguous_rows": 0},
    )
    for source_index, table in enumerate(soup.find_all("table")):
        counts["source_tables"] += 1
        rows = grid_rows(table)
        header = next(
            (
                (index, row)
                for index, row in enumerate(rows)
                if sum(is_period(cell["text"]) for cell in row) >= 2
            ),
            None,
        )
        if header is None:
            counts["without_year_headers"] += 1
            continue
        index, cells = header
        bands = [cell for cell in cells if cell["text"]]
        first_year = next(
            (i for i, cell in enumerate(bands) if is_period(cell["text"])), None
        )
        if first_year is None:
            continue
        bands = bands[first_year:]
        start = bands[0]["start"]
        normalized = []
        for source_row_index, row in enumerate(rows[index + 1 :], start=index + 1):
            label = clean(
                " ".join(cell["text"] for cell in row if cell["end"] <= start)
            )
            if not re.search(r"[A-Za-z]", label):
                continue
            if any(
                cell["text"] and cell["start"] < band["end"] < cell["end"]
                for cell in row
                for band in bands
            ):
                counts["ambiguous_rows"] += 1
                continue
            values = [
                clean(
                    " ".join(
                        cell["text"]
                        for cell in row
                        if band["start"] <= cell["start"] < band["end"]
                    )
                )
                for band in bands
            ]
            values = [re.sub(r"\s+%", "%", value) for value in values]
            if not any(re.search(r"\d", value) for value in values):
                continue
            facts = []
            for cell in row:
                for fact in cell["node"].find_all(
                    lambda tag: tag.name.lower() in {"ix:nonfraction", "ix:nonnumeric"}
                ):
                    facts.append(
                        {
                            "value": clean(fact.get_text()),
                            **{
                                key: fact.get(key)
                                for key in (
                                    "name",
                                    "contextref",
                                    "unitref",
                                    "scale",
                                    "decimals",
                                    "sign",
                                )
                                if fact.get(key) is not None
                            },
                        }
                    )
            normalized.append(
                {
                    "source_row_index": source_row_index,
                    "label": label,
                    "values": values,
                    "xbrl_facts": facts,
                }
            )
        if normalized:
            title, units = context(table)
            inline_units = next(
                (
                    cell["text"]
                    for row in rows[: index + 5]
                    for cell in row
                    if re.search(
                        r"in (?:millions|billions|thousands)", cell["text"], re.IGNORECASE
                    )
                ),
                None,
            )
            units = inline_units or units
            columns = [cell["text"] for cell in bands]
            tables.append(
                {
                    "table_index": len(tables),
                    "source_table_index": source_index,
                    "title": title,
                    "units": units,
                    "columns": columns,
                    "rows": normalized,
                    "markdown": markdown(columns, normalized),
                }
            )
    return tables, counts
