import pytest

import draftdown

SAMPLE = (
    "Body words here now.\n\n"
    "[^a]: Named footnote words.\n\n"
    "```draftnote\nDraft note words.\n```\n"
)


def test_journal_reproduces_the_legacy_primary_count():
    doc = draftdown.parse(SAMPLE)
    assert doc.count(draftdown.JOURNAL) == draftdown.count_words(SAMPLE)[0]


def test_everything_reproduces_the_legacy_unfiltered_count():
    doc = draftdown.parse(SAMPLE)
    assert doc.count(draftdown.EVERYTHING) == draftdown.count_words(SAMPLE)[1]


def test_journal_is_the_default_policy():
    doc = draftdown.parse(SAMPLE)
    assert doc.count() == doc.count(draftdown.JOURNAL)


def test_body_only_excludes_footnotes():
    doc = draftdown.parse(SAMPLE)
    assert doc.count(draftdown.BODY_ONLY) == doc.breakdown["body"]
    assert doc.count(draftdown.BODY_ONLY) < doc.count(draftdown.JOURNAL)


def test_policy_rejects_a_span_bucket_name():
    """The singular vocabulary belongs to spans, not counting. A typo here
    must fail loudly rather than silently total zero."""
    with pytest.raises(ValueError, match="proper_footnote"):
        draftdown.CountPolicy(frozenset({"body", "proper_footnote"}))


def test_policy_rejects_an_unknown_bucket():
    with pytest.raises(ValueError, match="nonsense"):
        draftdown.CountPolicy(frozenset({"nonsense"}))


def test_buckets_are_disjoint_so_policies_compose():
    doc = draftdown.parse(SAMPLE)
    assert sum(doc.breakdown.values()) == doc.count(draftdown.EVERYTHING)
