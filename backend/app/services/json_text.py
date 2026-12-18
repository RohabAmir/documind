"""Flatten JSON into readable text so it can be chunked and searched.

Each leaf value becomes a `path: value` line, where nested object keys are joined with dots and
array positions appear as `[n]`, e.g. `order.items[0].sku: A-1`. A top-level array is treated like
CSV rows: each element is its own block, and blocks are separated by blank lines. Null, empty
strings, empty objects and empty arrays are skipped. Booleans render as `true` or `false`.
Uses only the standard library.
"""

import json


def _render_scalar(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return str(value)


def _flatten(value: object, path: str, lines: list[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _flatten(child, f"{path}.{key}" if path else str(key), lines)
        return
    if isinstance(value, list):
        for index, child in enumerate(value):
            _flatten(child, f"{path}[{index}]", lines)
        return
    rendered = _render_scalar(value)
    if rendered is None:
        return
    lines.append(f"{path}: {rendered}" if path else rendered)


def json_to_text(text: str) -> str:
    """Parse ``text`` as JSON and render it as `path: value` lines.

    Raises ``json.JSONDecodeError`` (a ``ValueError``) when the input is not valid JSON.
    """
    data = json.loads(text)
    if isinstance(data, list):
        blocks = []
        for element in data:
            lines: list[str] = []
            _flatten(element, "", lines)
            if lines:
                blocks.append("\n".join(lines))
        return "\n\n".join(blocks)
    lines = []
    _flatten(data, "", lines)
    return "\n".join(lines)
