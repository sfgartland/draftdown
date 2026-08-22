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


NESTED = "# A\n\nalpha beta\n\n## B\n\ngamma\n\n[^n]: delta\n"


def test_section_count_matches_the_legacy_properties():
    root = draftdown.parse_markdown(NESTED)
    section_a = root.children[0]
    assert section_a.count(draftdown.JOURNAL) == section_a.own_word_count
    assert (
        section_a.count(draftdown.EVERYTHING)
        == section_a.own_unfiltered_word_count
    )


def test_section_recursive_count_includes_children():
    root = draftdown.parse_markdown(NESTED)
    section_a = root.children[0]
    recursive = section_a.count(draftdown.JOURNAL, recursive=True)
    assert recursive == section_a.total_word_count
    assert recursive > section_a.count(draftdown.JOURNAL)


def test_section_body_only_policy_excludes_the_footnote():
    root = draftdown.parse_markdown(NESTED)
    section_b = root.children[0].children[0]
    assert section_b.count(draftdown.BODY_ONLY) < section_b.count(
        draftdown.JOURNAL
    )
