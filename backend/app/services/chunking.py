"""Split text into overlapping chunks for retrieval.

Splits on paragraph boundaries first, then falls back to hard character
windows for oversized paragraphs, and carries `overlap` characters of
context from one chunk into the next.
"""


def chunk_text(text: str, size: int = 1000, overlap: int = 150) -> list[str]:
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and smaller than size")

    paragraphs = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
    pieces: list[str] = []
    for para in paragraphs:
        if len(para) <= size:
            pieces.append(para)
        else:
            step = size - overlap
            pieces.extend(para[i : i + size] for i in range(0, len(para), step))

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        candidate = f"{current}\n\n{piece}" if current else piece
        if len(candidate) <= size:
            current = candidate
            continue
        if current:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            joined = f"{tail}\n\n{piece}" if tail else piece
            current = joined if len(joined) <= size else piece
        else:
            current = piece
    if current:
        chunks.append(current)
    return chunks
