import json
from dataclasses import replace

import pytest

from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    CaptureCaveat,
    CommitInfo,
    DescentSignals,
    OriginRef,
    SentenceLineage,
    SourceRef,
    TaintRoot,
    Token,
    Unit,
)
from attribution.reports import agent_report, audit, blame, stats, worklist


HOOKED_AGENTS = ("claude", "codex")
THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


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
    assert clean.text.startswith(
        "DRIFT: uncaptured working-tree changes in drafts/a.md"
    )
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

    report = worklist(
        result,
        (path_a, path_b),
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    )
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
    # No lineages were supplied for this result, so nothing has descended --
    # confirms `descent`/`max_signal` never come from lineage *absence*.
    assert first.descent is False
    assert first.max_signal == 0.0
    encoded = report.to_json()
    assert encoded == json.dumps(
        report.to_dict(), ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )


def test_worklist_adds_a_third_tier_for_sentences_clean_at_the_token_layer():
    """A fully retyped LLM sentence has no agent/unknown tokens left, so the
    token layer alone would call it clean.  If its lineage still holds
    identity, worklist must still surface it -- as a lowest-priority
    `descended` item, never derived from the *absence* of a lineage record."""
    path = "drafts/c.md"
    tokens = (
        AttributedToken(
            Token("Claude", "claude", 0, 6, 1, "body", True),
            OriginRef("claude", "c1", path, 0),
        ),
        AttributedToken(
            Token("mystery", "mystery", 10, 17, 2, "body", True),
            OriginRef("unknown", "base", path, 1),
        ),
        AttributedToken(
            Token("Rewritten", "rewritten", 20, 29, 3, "body", True),
            OriginRef("human", "h1", path, 2),
        ),
        AttributedToken(
            Token("prose", "prose", 30, 35, 3, "body", True),
            OriginRef("human", "h1", path, 3),
        ),
    )
    sentences = (
        Unit("sentence", 0, 1, "s0"),
        Unit("sentence", 1, 2, "s1"),
        Unit("sentence", 2, 4, "s2"),
    )
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 4, "p"),))
    lineage = SentenceLineage(
        path,
        2,
        (TaintRoot("c1", "claude", path, 2, ("rewritten", "prose")),),
        # vocabulary still holds (0.90 > 0.50), so this root's identity persists.
        ((DescentSignals(0.10, 0.30, 0.90),),),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result, (path,), False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )

    assert [(item.status, item.descent) for item in report.items] == [
        ("tainted", False),
        ("unknown", False),
        ("descended", True),
    ]
    descended_item = report.items[-1]
    assert descended_item.agent_tokens == 0
    assert descended_item.unknown_tokens == 0
    assert descended_item.origin_refs == ()
    assert descended_item.max_signal == 0.9
    assert "descended" in report.text
    assert "0.900" in report.text


def test_is_open_descent_gates_on_a_token_clean_still_descended_span():
    """Fix round 1: `_is_open_descent` is the one shared gate `_descended_work_item`
    (this module) and the HTML viewer's descent overlay both defer to, so a
    future retune of the rule cannot silently reach one call site and not the
    other. Pinned here as a plain truth table on the extracted helper."""
    from attribution.reports import _is_open_descent

    assert _is_open_descent(0, 0, True) is True
    assert _is_open_descent(1, 0, True) is False  # known-agent token present
    assert _is_open_descent(0, 1, True) is False  # unknown token present
    assert _is_open_descent(0, 0, False) is False  # not descended at all


def test_worklist_never_surfaces_a_sentence_whose_frontier_already_broke():
    """A broken lineage must not produce a `descended` item -- the token layer
    already says clean, and the drift signals confirm the identity is gone."""
    path = "drafts/d.md"
    tokens = (
        AttributedToken(
            Token("Rewritten", "rewritten", 0, 9, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),))
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten",)),),
        # every signal at or below threshold: broken.
        ((DescentSignals(0.20, 0.50, 0.50),),),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result, (path,), False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )

    assert report.items == ()


def test_unit_rows_report_descended_status_for_a_token_layer_clean_unit():
    path = "drafts/e.md"
    tokens = (
        AttributedToken(
            Token("Rewritten", "rewritten", 0, 9, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
        AttributedToken(
            Token("prose", "prose", 10, 15, 1, "body", True),
            OriginRef("human", "h1", path, 1),
        ),
    )
    sentences = (Unit("sentence", 0, 2, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 2, "p"),))
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten", "prose")),),
        ((DescentSignals(0.10, 0.30, 0.90),),),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    lines = agent_report(
        result,
        path,
        by="sentence",
        only_flagged=False,
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    ).splitlines()
    row = json.loads(lines[0])

    assert row["status"] == "descended"
    assert row["descent"] is True
    assert row["max_signal"] == 0.9

    # only_flagged must treat a live descent as flagged too, not just
    # agent/unknown tokens.
    flagged_lines = agent_report(
        result,
        path,
        by="sentence",
        only_flagged=True,
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    ).splitlines()
    assert len(flagged_lines) == 1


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
        thresholds=THRESHOLDS,
    )
    lines = agent_report(
        result,
        "drafts/a.md",
        by="sentence",
        only_flagged=True,
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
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
