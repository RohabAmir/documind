import pytest

from app.services.keyword_search import BM25Index, tokenize


def test_tokenize_lowercases_and_drops_punctuation():
    assert tokenize("Refund-Policy: 30 days!") == ["refund", "policy", "30", "days"]


def test_chunk_with_the_query_term_ranks_first():
    index = BM25Index()
    index.add("billing", "invoices and billing address changes")
    index.add("refunds", "refund policy for annual plans")
    index.add("soil", "soil chemistry and nitrogen levels")

    hits = index.search("annual plan refund", limit=3)

    assert [hit.key for hit in hits] == ["refunds"]
    assert hits[0].score > 0.0


def test_rare_terms_outweigh_common_terms():
    index = BM25Index()
    index.add("a", "the widget ships on monday")
    index.add("b", "the gadget ships on tuesday")
    index.add("c", "the box ships on friday")

    # "widget" appears in one chunk, "the" in all three.
    assert [hit.key for hit in index.search("the widget", limit=3)][0] == "a"
    assert index.search("the", limit=3)[0].score < index.search("widget", limit=3)[0].score


def test_repeated_terms_saturate():
    index = BM25Index()
    index.add("once", "refund policy")
    index.add("many", "refund refund refund refund refund policy")
    index.add("filler", "unrelated text about shipping")

    once = index.search("refund", limit=3)
    many = {hit.key: hit.score for hit in once}

    assert many["many"] > many["once"]
    assert many["many"] < 5 * many["once"]


def test_shorter_chunk_wins_when_term_frequency_is_equal():
    index = BM25Index()
    index.add("short", "refund policy")
    index.add("long", "refund policy " + "filler words " * 30)

    assert [hit.key for hit in index.search("refund", limit=2)] == ["short", "long"]


def test_matching_is_case_and_punctuation_insensitive():
    index = BM25Index()
    index.add("doc", "Refund policy: see section 4.")

    assert [hit.key for hit in index.search("REFUND?", limit=1)] == ["doc"]


def test_chunks_without_query_terms_are_not_returned():
    index = BM25Index()
    index.add("doc", "refund policy")

    assert index.search("soil nitrogen", limit=5) == []


def test_empty_query_and_empty_index_return_no_hits():
    index = BM25Index()
    assert index.search("refund", limit=5) == []

    index.add("doc", "refund policy")
    assert index.search("", limit=5) == []
    assert index.search("!!!", limit=5) == []


def test_single_chunk_corpus_still_matches():
    index = BM25Index()
    index.add("only", "refund policy")

    hits = index.search("refund", limit=1)

    assert [hit.key for hit in hits] == ["only"]
    assert hits[0].score > 0.0


def test_all_empty_chunks_do_not_divide_by_zero():
    index = BM25Index()
    index.add("blank", "")
    index.add("also-blank", "   ")

    assert index.search("refund", limit=5) == []


def test_limit_caps_the_number_of_hits():
    index = BM25Index()
    for i in range(5):
        index.add(f"doc{i}", f"refund policy version {i}")

    assert len(index.search("refund", limit=2)) == 2


def test_ties_are_broken_by_key():
    index = BM25Index()
    index.add("zeta", "refund policy")
    index.add("alpha", "refund policy")

    assert [hit.key for hit in index.search("refund", limit=2)] == ["alpha", "zeta"]


def test_adding_an_existing_key_is_rejected():
    index = BM25Index()
    index.add("doc", "refund policy")

    with pytest.raises(ValueError):
        index.add("doc", "something else")
    assert len(index) == 1


def test_len_counts_indexed_chunks():
    index = BM25Index()
    assert len(index) == 0
    index.add("a", "refund")
    index.add("b", "policy")
    assert len(index) == 2


@pytest.mark.parametrize("limit", [0, -2])
def test_invalid_limit_rejected(limit):
    index = BM25Index()
    index.add("doc", "refund policy")

    with pytest.raises(ValueError):
        index.search("refund", limit=limit)


def test_negative_k1_rejected():
    with pytest.raises(ValueError):
        BM25Index(k1=-0.1)


@pytest.mark.parametrize("b", [-0.1, 1.1])
def test_b_outside_unit_interval_rejected(b):
    with pytest.raises(ValueError):
        BM25Index(b=b)
