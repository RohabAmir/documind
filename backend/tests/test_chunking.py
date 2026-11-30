import pytest

from app.services.chunking import chunk_text


def test_short_text_single_chunk():
    assert chunk_text("hello\n\nworld", size=100, overlap=10) == ["hello\n\nworld"]


def test_chunks_respect_size():
    text = "\n\n".join(f"Paragraph {i} " + "x" * 80 for i in range(30))
    chunks = chunk_text(text, size=300, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 300 for c in chunks)


def test_long_paragraph_is_windowed():
    chunks = chunk_text("a" * 2500, size=1000, overlap=100)
    assert len(chunks) == 3 and all(len(c) <= 1000 for c in chunks)


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, 100), (100, -1)])
def test_invalid_params(size, overlap):
    with pytest.raises(ValueError):
        chunk_text("x", size=size, overlap=overlap)


def test_empty_text():
    assert chunk_text("   \n\n  ") == []
