import pytest

from attribution.descent import (
    content_norms,
    edit_similarity,
    survival,
    vocabulary_overlap,
)


def test_survival_is_agent_fraction_of_tokens():
    assert survival(3, 12) == 0.25


def test_survival_of_empty_sentence_is_zero():
    assert survival(0, 0) == 0.0


def test_edit_similarity_of_identical_text_is_one():
    tokens = ("the", "cat", "sat", "on", "the", "mat")
    assert edit_similarity(tokens, tokens) == 1.0


def test_edit_similarity_of_disjoint_text_is_zero():
    assert edit_similarity(("alpha", "beta"), ("gamma", "delta")) == 0.0


def test_edit_similarity_counts_a_block_shift_as_one_operation():
    """TER charges a moved block one edit, so a pure reorder stays high.

    This is the property that distinguishes TER from Levenshtein and the
    reason the spec pins sacrebleu rather than hand-rolling the metric.
    """
    root = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta")
    shifted = ("delta", "epsilon", "zeta", "alpha", "beta", "gamma")
    assert edit_similarity(shifted, root) > 0.5


def test_edit_similarity_is_clamped_to_unit_interval():
    root = ("one",)
    current = tuple(f"w{index}" for index in range(50))
    assert 0.0 <= edit_similarity(current, root) <= 1.0


def test_vocabulary_overlap_is_jaccard_of_content_words():
    # union = {cat, sat, mat, dog}, intersection = {cat, sat, mat}
    assert vocabulary_overlap(
        ("the", "cat", "sat", "on", "the", "mat"),
        ("a", "cat", "sat", "on", "a", "mat", "dog"),
    ) == pytest.approx(3 / 4)


def test_vocabulary_overlap_ignores_word_order():
    left = ("beta", "alpha", "gamma")
    right = ("gamma", "beta", "alpha")
    assert vocabulary_overlap(left, right) == 1.0


def test_vocabulary_overlap_of_stopwords_only_is_zero():
    assert vocabulary_overlap(("the", "of"), ("a", "and")) == 0.0


def test_content_norms_drops_function_words():
    assert content_norms(("the", "organism", "is", "prior")) == ("organism", "prior")


def test_content_norms_keeps_duplicates_and_order():
    assert content_norms(("nature", "and", "nature")) == ("nature", "nature")


def test_content_norms_of_only_function_words_is_empty():
    assert content_norms(("a", "it")) == ()
