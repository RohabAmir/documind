import math

import pytest

from app.llm.embeddings import EmbeddingProvider, HashingEmbedder


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_output_has_requested_dimensions_per_text():
    embedder = HashingEmbedder(dimensions=32)
    vectors = embedder.embed(["one two", "three"])
    assert embedder.dimensions == 32
    assert len(vectors) == 2
    assert all(len(v) == 32 for v in vectors)


def test_same_text_gives_same_vector_across_instances():
    a = HashingEmbedder(dimensions=64).embed(["Quarterly revenue report"])[0]
    b = HashingEmbedder(dimensions=64).embed(["Quarterly revenue report"])[0]
    assert a == b


def test_vectors_are_unit_length():
    vector = HashingEmbedder().embed(["the quick brown fox jumps over the lazy dog"])[0]
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0)


def test_matching_text_scores_higher_than_unrelated_text():
    embedder = HashingEmbedder(dimensions=512)
    query, related, unrelated = embedder.embed(
        ["refund policy for annual plans", "our refund policy for annual plans", "soil chemistry"]
    )
    assert _cosine(query, related) > _cosine(query, unrelated)


def test_case_and_punctuation_are_ignored():
    embedder = HashingEmbedder(dimensions=128)
    a, b = embedder.embed(["Hello, WORLD!", "hello world"])
    assert a == b


def test_text_without_tokens_is_zero_vector():
    vector = HashingEmbedder(dimensions=16).embed(["   ... !!! "])[0]
    assert vector == [0.0] * 16


def test_empty_batch_returns_empty_list():
    assert HashingEmbedder().embed([]) == []


@pytest.mark.parametrize("dimensions", [0, -4])
def test_invalid_dimensions_rejected(dimensions):
    with pytest.raises(ValueError):
        HashingEmbedder(dimensions=dimensions)


def test_hashing_embedder_satisfies_protocol():
    provider: EmbeddingProvider = HashingEmbedder()
    assert provider.dimensions == 256
