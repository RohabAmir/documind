"""Render CSV rows as readable text so they can be chunked and searched.

Each row becomes a block of `column: value` lines, and rows are separated by blank lines so
the chunker keeps one row together where it can. Empty cells are skipped, and cells beyond the
header are named `column_<n>`.
"""

import csv
import io


def csv_to_text(text: str) -> str:
    reader = csv.reader(io.StringIO(text, newline=""))
    header: list[str] = []
    blocks: list[str] = []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if not header:
            header = [cell.strip() for cell in row]
            continue
        lines = []
        for index, cell in enumerate(row):
            value = cell.strip()
            if not value:
                continue
            name = header[index] if index < len(header) and header[index] else f"column_{index + 1}"
            lines.append(f"{name}: {value}")
        if lines:
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks)
