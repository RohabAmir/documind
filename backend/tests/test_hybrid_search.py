import pytest

from app.services.hybrid_search import DEFAULT_RRF_K, reciprocal_rank_fusion


def test_single_list_keeps_its_order():
    fused = reciprocal_rank_fusion([["a", "b", "c"]], limit=3)

    assert [hit.key for hit in fused] == ["a", "b", "c"]


def test_score_is_sum_of_reciprocal_ranks():
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "a"]], k=60, limit=2)
    scores = {hit.key: hit.score for hit in fused}

    # a: rank 1 in one list, rank 2 in the other. b is the mirror image, so both tie.
    expected = 1 / 61 + 1 / 62
    assert scores["a"] == pytest.approx(expected)
    assert scores["b"] == pytest.approx(expected)


def test_key_found_by_both_retrievers_beats_key_found_by_one():
    vector_ranking = ["semantic-only", "shared"]
    keyword_ranking = ["shared", "keyword-only"]

    fused = reciprocal_rank_fusion([vector_ranking, keyword_ranking], limit=3)

    assert fused[0].key == "shared"


def test_consistent_mid_ranks_can_beat_a_single_first_place():
    # "top" is first in list one and absent from list two: 1/61.
    # "steady" is second in both lists: 1/62 + 1/62, which is larger.
    fused = reciprocal_rank_fusion([["top", "steady"], ["other", "steady"]], limit=3)

    assert fused[0].key == "steady"
    scores = {hit.key: hit.score for hit in fused}
    assert scores["steady"] == pytest.approx(2 / 62)
    assert scores["top"] == pytest.approx(1 / 61)


def test_duplicate_key_in_one_list_counts_only_at_its_best_rank():
    once = reciprocal_rank_fusion([["a", "b"]], limit=2)
    repeated = reciprocal_rank_fusion([["a", "b", "a"]], limit=2)

    assert {hit.key: hit.score for hit in once} == {hit.key: hit.score for hit in repeated}


def test_ties_are_broken_by_key():
    fused = reciprocal_rank_fusion([["zeta"], ["alpha"]], limit=2)

    assert [hit.key for hit in fused] == ["alpha", "zeta"]


def test_empty_inputs_return_no_hits():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []


def test_limit_caps_the_number_of_hits():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["d", "e"]], limit=2)

    assert len(fused) == 2


def test_default_k_is_the_conventional_sixty():
    assert DEFAULT_RRF_K == 60
    fused = reciprocal_rank_fusion([["a"]])

    assert fused[0].score == pytest.approx(1 / 61)


def test_larger_k_flattens_the_gap_between_ranks():
    steep = reciprocal_rank_fusion([["a", "b"]], k=1, limit=2)
    flat = reciprocal_rank_fusion([["a", "b"]], k=1000, limit=2)

    steep_gap = steep[0].score - steep[1].score
    flat_gap = flat[0].score - flat[1].score
    assert steep_gap > flat_gap > 0.0


@pytest.mark.parametrize("k", [0, -1])
def test_invalid_k_rejected(k):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], k=k)


@pytest.mark.parametrize("limit", [0, -3])
def test_invalid_limit_rejected(limit):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], limit=limit)
