import json
from dataclasses import replace

import pytest

from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    CaptureCaveat,
    CommitInfo,
    OriginRef,
    SourceRef,
    Token,
    Unit,
)
from attribution.reports import agent_report, audit, blame, stats, worklist


HOOKED_AGENTS = ("claude", "codex")


def result_for(entries, *, path="drafts/a.md", caveats=()):
    """Build one-token sentences with deliberately visible report coordinates."""
    tokens = tuple(
        AttributedToken(
            Token(
                text,
                text.casefold(),
                index * 10,
                index * 10 + len(text),
                index + 1,
                bucket,
                True,
            ),
            OriginRef(agent, commit, path, index),
        )
        for index, (text, agent, bucket, commit) in enumerate(entries)
    )
    sentences = tuple(Unit("sentence", i, i + 1, str(i)) for i in range(len(tokens)))
    return AnalysisResult(
        "tip",
        (
            AnalyzedFile(
                path,
                "tip",
                tokens,
                sentences,
                (Unit("paragraph", 0, len(tokens), "p"),),
            ),
        ),
        (
            CommitInfo("baseline", "2026-01-01T00:00:00Z", "unknown", "baseline"),
            CommitInfo("claude", "2026-02-01T00:00:00Z", "claude", "hook"),
            CommitInfo("codex", "2026-03-01T00:00:00Z", "codex", "watcher"),
            CommitInfo("human", "2026-04-01T00:00:00Z", "human", "watcher"),
        ),
        caveats,
    )


def test_audit_fails_only_for_known_agent_tokens_and_warns_for_unknown():
    entries = [
        *(("human", "human", "body", "human"),) * 5,
        *(("unknown", "unknown", "body", "baseline"),) * 7,
        *(("claude", "claude", "body", "claude"),) * 3,
        *(("codex", "codex", "body", "codex"),) * 2,
    ]
    report = audit(
        result_for(entries), ("drafts/a.md",), False, hooked_agents=HOOKED_AGENTS
    )

    assert report.exit_code == 1
    assert report.known_agent_tokens == 5
    assert "claude: 3" in report.text
    assert "codex: 2" in report.text
    assert report.text.startswith(
        "WARNING: 7 unknown tokens; origin is inconclusive "
        "(7 pre-baseline, 0 conflicting-history)"
    )
    assert "GUARANTEE SCOPE:" in report.text

    no_known = audit(
        result_for(entries[:12]),
        ("drafts/a.md",),
        False,
        hooked_agents=HOOKED_AGENTS,
    )
    assert no_known.exit_code == 0
    assert no_known.text.startswith(
        "WARNING: 7 unknown tokens; origin is inconclusive "
        "(7 pre-baseline, 0 conflicting-history)"
    )

    human_only = audit(
        result_for(entries[:5]),
        ("drafts/a.md",),
        False,
        hooked_agents=HOOKED_AGENTS,
    )
    assert human_only.exit_code == 0
    assert not human_only.text.startswith("WARNING:")


def test_submitted_only_includes_body_and_proper_footnotes_only():
    entries = [
        ("body", "claude", "body", "claude"),
        ("footnote", "codex", "proper_footnote", "codex"),
        ("draft", "claude", "draftnote", "claude"),
        ("keep", "claude", "keepnote", "claude"),
        ("inline", "claude", "inline_footnote", "claude"),
        ("code", "claude", "apparatus", "claude"),
    ]
    report = audit(
        result_for(entries), ("drafts/a.md",), True, hooked_agents=HOOKED_AGENTS
    )

    assert report.known_agent_tokens == 2
    assert report.by_bucket == {"body": 1, "proper_footnote": 1}


def test_default_audit_reports_both_totals_and_the_analysed_ledger_tip():
    """Spec §5.1: the default audit shows all buckets *and* the submitted subset."""
    entries = [
        ("body", "claude", "body", "claude"),
        ("footnote", "codex", "proper_footnote", "codex"),
        ("draft", "claude", "draftnote", "claude"),
        ("inline", "unknown", "inline_footnote", "baseline"),
        ("kept", "unknown", "body", "baseline"),
    ]
    report = audit(
        result_for(entries), ("drafts/a.md",), False, hooked_agents=HOOKED_AGENTS
    )

    assert report.known_agent_tokens == 3
    assert report.submitted_known_agent_tokens == 2
    assert report.unknown_tokens == 2
    assert report.submitted_unknown_tokens == 1
    assert (
        "SUBMITTED (body + proper footnotes): 2 known-agent tokens, 1 unknown tokens."
        in report.text
    )
    assert "ledger tip=tip" in report.text
    assert json.loads(report.to_json())["ledger_tip"] == "tip"


def test_audit_drift_outranks_a_clean_or_failing_verdict():
    """Uncaptured content means the verdict is undeterminable, not clean."""
    clean = audit(
        result_for([("body", "human", "body", "human")]),
        ("drafts/a.md",),
        False,
        hooked_agents=HOOKED_AGENTS,
        drift_paths=("drafts/a.md",),
    )
    tainted = audit(
        result_for([("body", "claude", "body", "claude")]),
        ("drafts/a.md",),
        False,
        hooked_agents=HOOKED_AGENTS,
        drift_paths=("drafts/a.md",),
    )

    assert clean.exit_code == 2
    assert tainted.exit_code == 2
    assert clean.text.startswith("DRIFT: uncaptured working-tree changes in drafts/a.md")
    assert json.loads(clean.to_json())["drift_paths"] == ["drafts/a.md"]


def test_worklist_groups_adjacent_tokens_and_stably_ranks_known_before_unknown():
    path_a = "drafts/a.md"
    path_b = "drafts/b.md"
    file_a_tokens = (
        AttributedToken(
            Token("Claude", "claude", 0, 6, 1, "body", True),
            OriginRef("claude", "c1", path_a, 0),
        ),
        AttributedToken(
            Token("again", "again", 7, 12, 1, "body", True),
            OriginRef("claude", "c1", path_a, 1),
        ),
        AttributedToken(
            Token("unknown", "unknown", 13, 20, 1, "body", True),
            OriginRef("unknown", "base", path_a, 2),
        ),
    )
    file_b_tokens = (
        AttributedToken(
            Token("unknown", "unknown", 0, 7, 1, "body", True),
            OriginRef("unknown", "base", path_b, 0),
        ),
    )
    result = AnalysisResult(
        "tip",
        (
            AnalyzedFile(
                path_b,
                "tip",
                file_b_tokens,
                (Unit("sentence", 0, 1, "b"),),
                (Unit("paragraph", 0, 1, "b"),),
            ),
            AnalyzedFile(
                path_a,
                "tip",
                file_a_tokens,
                (Unit("sentence", 0, 3, "a"),),
                (Unit("paragraph", 0, 3, "a"),),
            ),
        ),
        (),
        (),
    )

    report = worklist(result, (path_a, path_b), False, hooked_agents=HOOKED_AGENTS)
    assert [(item.path, item.start, item.status) for item in report.items] == [
        (path_a, 0, "mixed"),
        (path_b, 0, "unknown"),
    ]
    first = report.items[0]
    assert (first.line_start, first.line_end, first.bucket, first.token_count) == (
        1,
        1,
        "body",
        3,
    )
    assert first.agent_tokens == 2
    assert first.unknown_tokens == 1
    assert {ref["commit"] for ref in first.origin_refs} == {"base", "c1"}
    assert first.descent is None
    assert first.max_signal is None
    encoded = report.to_json()
    assert encoded == json.dumps(
        report.to_dict(), ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )


def test_blame_stats_and_agent_report_use_token_origins_and_since_filtering():
    result = result_for(
        [
            ("human", "human", "body", "human"),
            ("claude", "claude", "body", "claude"),
            ("unknown", "unknown", "body", "baseline"),
        ],
        caveats=(CaptureCaveat("codex", "watcher", "codex", ("drafts/a.md",)),),
    )

    assert "human" in blame(result, "drafts/a.md").text
    current = stats(result)
    assert current.counts == {"claude": 1, "human": 1, "unknown": 1}
    assert current.shares["claude"] == pytest.approx(1 / 3)
    assert stats(result, since="claude").counts == {"claude": 1, "human": 1}
    assert stats(result, since="2026-03-01").counts == {"human": 1}
    assert "status" in agent_report(
        result,
        "drafts/a.md",
        by="sentence",
        only_flagged=True,
        output="tsv",
        hooked_agents=HOOKED_AGENTS,
    )
    lines = agent_report(
        result,
        "drafts/a.md",
        by="sentence",
        only_flagged=True,
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
    ).splitlines()
    assert len(lines) == 2
    assert all("origin_refs" in json.loads(line) for line in lines)


def test_audit_json_categories_unknown_origins_without_commit_authors():
    unknown = result_for([("unknown", "unknown", "body", "baseline")])
    file = unknown.files[0]
    conflict_origin = OriginRef(
        "unknown",
        "conflict",
        "drafts/a.md",
        1,
        (
            SourceRef("claude", "claude", "drafts/source.md", 0),
            SourceRef("human", "human", "drafts/other.md", 0),
        ),
    )
    conflict_token = AttributedToken(
        Token("conflict", "conflict", 10, 18, 2, "body", True), conflict_origin
    )
    mixed = replace(
        unknown,
        files=(
            replace(
                file,
                tokens=(*file.tokens, conflict_token),
                sentences=(
                    *file.sentences,
                    Unit("sentence", 1, 2, "conflict"),
                ),
                paragraphs=(Unit("paragraph", 0, 2, "mixed"),),
            ),
        ),
    )

    report = audit(unknown, ("drafts/a.md",), False, hooked_agents=HOOKED_AGENTS)
    assert report.to_dict()["warning"] == (
        "1 unknown tokens; origin is inconclusive "
        "(1 pre-baseline, 0 conflicting-history)"
    )
    assert report.baseline_unknown_tokens == 1
    assert report.conflict_unknown_tokens == 0

    mixed_report = audit(mixed, ("drafts/a.md",), False, hooked_agents=HOOKED_AGENTS)
    assert mixed_report.exit_code == 0
    assert mixed_report.unknown_tokens == 2
    assert mixed_report.baseline_unknown_tokens == 1
    assert mixed_report.conflict_unknown_tokens == 1
    assert mixed_report.to_dict()["baseline_unknown_tokens"] == 1
    assert mixed_report.to_dict()["conflict_unknown_tokens"] == 1
    assert mixed_report.to_dict()["warning"] == (
        "2 unknown tokens; origin is inconclusive "
        "(1 pre-baseline, 1 conflicting-history)"
    )

    human_only = audit(
        result_for([("human", "human", "body", "human")]),
        ("drafts/a.md",),
        False,
        hooked_agents=HOOKED_AGENTS,
    )
    assert "warning" not in human_only.to_dict()


def test_stats_date_since_compares_each_origin_date_not_ledger_position():
    result = replace(
        result_for(
            [
                ("march", "claude", "body", "march"),
                ("january", "human", "body", "january"),
            ]
        ),
        commits=(
            CommitInfo("march", "2026-03-01T00:00:00Z", "claude", "hook"),
            CommitInfo("january", "2026-01-01T00:00:00Z", "human", "watcher"),
        ),
    )

    assert stats(result, since="2026-02-01").counts == {"claude": 1}


def test_reports_require_explicit_configured_agent_keys():
    human_only = result_for([("human", "human", "body", "human")])

    with pytest.raises(TypeError):
        audit(human_only, ("drafts/a.md",), False)

    configured = audit(human_only, ("drafts/a.md",), False, hooked_agents=HOOKED_AGENTS)
    assert configured.to_dict()["guarantee_scope"]["hooked_agents"] == [
        "claude",
        "codex",
    ]


# --- uncertain must never be reported as the author's own writing ----------

UNCERTAIN_ENTRIES = [
    ("Prose", "uncertain", "body", "c1"),
    ("from", "uncertain", "body", "c1"),
    ("the", "uncertain", "body", "c1"),
    ("outage", "uncertain", "body", "c1"),
]


def test_audit_reports_uncertain_tokens_rather_than_passing_silently():
    """A capture outage must never audit as clean without saying so.

    Uncertain text has no known-agent tokens and is not literally `unknown`, so
    before this it was counted nowhere and the audit printed nothing about it --
    while `attr report` called it human.
    """
    report = audit(result_for(UNCERTAIN_ENTRIES), hooked_agents=HOOKED_AGENTS)

    assert report.uncertain_tokens == 4
    assert report.unverified_tokens == 4
    assert "WARNING" in report.text
    assert "uncertain" in report.text.lower()
    # The verdict line itself, not merely the warning above it.
    verdict = next(ln for ln in report.text.splitlines() if ln.startswith("AUDIT:"))
    assert "4 uncertain tokens" in verdict
    assert report.to_dict()["uncertain_tokens"] == 4


def test_a_unit_of_uncertain_text_is_not_labelled_human():
    """The exact false claim R2 exists to prevent."""
    out = agent_report(
        result_for(UNCERTAIN_ENTRIES), "drafts/a.md", by="paragraph",
        output="tsv", hooked_agents=HOOKED_AGENTS,
    )
    header, row = (line.split("\t") for line in out.splitlines()[:2])

    assert len(header) == len(row), "header and row must not misalign"
    fields = dict(zip(header, row))
    assert fields["status"] == "uncertain"
    assert fields["uncertain_tokens"] == "4"


def test_worklist_offers_uncertain_text_for_rewriting():
    report = worklist(
        result_for(UNCERTAIN_ENTRIES), ("drafts/a.md",), False,
        hooked_agents=HOOKED_AGENTS,
    )

    assert report.items, "uncertain text cannot be claimed, so it must be listed"


def test_purely_human_text_is_still_human():
    """Guard the fix: this must not make everything uncertain."""
    human = audit(
        result_for([("Mine", "human", "body", "c1")]), hooked_agents=HOOKED_AGENTS
    )
    assert human.uncertain_tokens == 0
    assert human.exit_code == 0


def test_isolated_agent_runs_are_reported_but_not_reclassified():
    """Fragments are labelled, never moved out of the agent total.

    `_inherit_local` inherits any SequenceMatcher equal-run, so a wholly
    rewritten paragraph can leave stray "the"/"of" attributed to the agent.
    Dropping those would move agent tokens into `human` -- the false-clean
    direction -- so they are counted and flagged, not discounted.
    """
    entries = [
        ("Alpha", "claude", "body", "c1"),   # isolated: run of 1
        ("mine", "human", "body", "c2"),
        ("Beta", "claude", "body", "c1"),    # isolated: run of 1
        ("yours", "human", "body", "c2"),
    ]
    report = audit(result_for(entries), hooked_agents=HOOKED_AGENTS)

    assert report.known_agent_tokens == 2, "still counted as agent tokens"
    assert report.agent_fragment_tokens == 2
    assert report.exit_code == 1, "a fragment must still fail the audit"
    assert "isolated runs" in report.text
    assert "not discounted" in report.text


def test_a_long_contiguous_agent_run_is_not_called_a_fragment():
    entries = [(w, "claude", "body", "c1") for w in
               ("The", "categories", "of", "the", "understanding")]

    report = audit(result_for(entries), hooked_agents=HOOKED_AGENTS)

    assert report.known_agent_tokens == 5
    assert report.agent_fragment_tokens == 0, "contiguous prose is not an artefact"
    assert "isolated runs" not in report.text
