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
from attribution.reports import _SUBMITTED_BUCKETS, agent_report, audit, blame
from attribution.reports import lineage as lineage_report
from attribution.reports import stats, worklist
from attribution.tokenizer import PROSE_BUCKETS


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
                "hash",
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
                "hash",
            ),
            AnalyzedFile(
                path_a,
                "tip",
                file_a_tokens,
                (Unit("sentence", 0, 3, "a"),),
                (Unit("paragraph", 0, 3, "a"),),
                "hash",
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
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 4, "p"),), "hash")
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
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),), "hash")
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


def test_work_items_carry_the_hull_span():
    """The hull locates the surviving machine wording inside the sentence --
    narrower than the sentence itself, not the whole span rubber-stamped
    back.  Descendants 1 and 3 survive out of a five-token sentence; token 2
    sits between them and is pulled into the hull too (a human word planted
    between two survivors), but tokens 0 and 4 -- outside the descendant
    extrema -- are not."""
    path = "drafts/hull.md"
    tokens = (
        AttributedToken(
            Token("The", "the", 0, 3, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
        AttributedToken(
            Token("rewritten", "rewritten", 10, 19, 1, "body", True),
            OriginRef("human", "h1", path, 1),
        ),
        AttributedToken(
            Token("sentence", "sentence", 20, 28, 1, "body", True),
            OriginRef("human", "h1", path, 2),
        ),
        AttributedToken(
            Token("continues", "continues", 30, 39, 1, "body", True),
            OriginRef("human", "h1", path, 3),
        ),
        AttributedToken(
            Token("here", "here", 40, 44, 1, "body", True),
            OriginRef("human", "h1", path, 4),
        ),
    )
    sentences = (Unit("sentence", 0, 5, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 5, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten", "sentence", "continues")),),
        # every signal well above threshold: still descended.
        ((DescentSignals(0.30, 0.60, 0.60),),),
        (),
        ((1, 3),),  # tokens 1 and 3 survive; 2 did not
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result, (path,), False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )

    assert [item.status for item in report.items] == ["descended"]
    item = report.items[0]
    assert (item.start, item.end) == (0, 44)  # the whole sentence, token-clean
    assert item.hull_start is not None
    assert item.hull_end is not None
    assert item.hull_start >= item.start
    assert item.hull_end <= item.end
    assert (item.hull_start, item.hull_end) == (10, 39)
    assert (item.hull_end - item.hull_start) < (item.end - item.start)
    assert item.to_dict()["hull_start"] == 10
    assert item.to_dict()["hull_end"] == 39
    assert json.loads(report.to_json())["items"][0]["hull_start"] == 10


def test_work_items_hull_is_none_when_the_descendant_set_is_empty():
    """A freshly minted root or a `SentenceLineage` with no descendants
    recorded at all (the pre-Phase-3-descendants default `()`, still used by
    several fixtures in this file) has measured nothing -- the hull must
    read `None`/`None`, never `0`/`0`, which would look like a real span at
    the start of the file."""
    path = "drafts/hull-empty.md"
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
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 2, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten", "prose")),),
        ((DescentSignals(0.30, 0.60, 0.60),),),
        (),
        # descendants omitted entirely -- defaults to (), mismatched against
        # one root, exactly the shape several pre-existing fixtures use.
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result, (path,), False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )

    assert [item.status for item in report.items] == ["descended"]
    item = report.items[0]
    assert item.descent is True  # still descended -- frontier alone decides that
    assert item.hull_start is None
    assert item.hull_end is None
    assert item.to_dict()["hull_start"] is None
    assert item.to_dict()["hull_end"] is None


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
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 2, "p"),), "hash")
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


def test_agent_report_tsv_renders_an_empty_frontier_signal_as_na():
    """Fix round 3 (final review, item 2): an empty frontier means "freshly
    authored, nothing measured against the root yet" -- the MOST descended
    case, 36% of records on the real draft -- but `resolve()` reports it as
    signal 0.0, the same number a barely-descended sentence would show. The
    TSV renderer must show `n/a`, never `0.000`; the stored/JSON value keeps
    full precision, unchanged."""
    path = "drafts/f.md"
    tokens = (
        AttributedToken(
            Token("Rewritten", "rewritten", 0, 9, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten",)),),
        ((),),  # empty frontier: nothing measured against the root yet
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    jsonl = agent_report(
        result,
        path,
        by="sentence",
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    ).splitlines()
    row = json.loads(jsonl[0])
    assert row["descent"] is True
    assert row["max_signal"] == 0.0  # JSON keeps full fidelity, untouched

    tsv = agent_report(
        result,
        path,
        by="sentence",
        output="tsv",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    )
    columns = tsv.splitlines()[1].split("\t")
    assert columns[-2] == "n/a"  # the max_signal column
    assert "0.000" not in tsv


def test_worklist_text_renders_an_empty_frontier_signal_as_na():
    path = "drafts/h.md"
    tokens = (
        AttributedToken(
            Token("Rewritten", "rewritten", 0, 9, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten",)),),
        ((),),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result, (path,), False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )

    assert [item.status for item in report.items] == ["descended"]
    assert report.items[0].max_signal == 0.0  # struct/JSON fidelity untouched
    assert json.loads(report.to_json())["items"][0]["max_signal"] == 0.0
    assert "n/a" in report.text
    assert "0.000" not in report.text


def test_worklist_text_states_the_descended_tier_is_nearly_unreachable():
    """D6: the tier legend must say why the `descended` tier is empty rather
    than silently presenting an unreachable tier as a working feature (spec
    §6/D6) -- verbatim-retyped machine prose exact-rematches and lands in
    the tainted tier instead, so reaching `descended` needs an alignment
    accident. Narrative belongs in `.text`, never in the JSON data shape."""
    result = AnalysisResult("tip", (), (), ())
    report = worklist(
        result, None, False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )

    assert report.items == ()
    assert "descended" in report.text
    assert "nearly unreachable" in report.text
    assert "nearly unreachable" not in report.to_json()


def test_lineage_report_text_renders_an_empty_frontier_signal_as_na():
    path = "drafts/g.md"
    tokens = (
        AttributedToken(
            Token("Claude", "claude", 0, 6, 1, "body", True),
            OriginRef("claude", "c1", path, 0),
        ),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(path, "c1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),), "hash")
    lineage_record = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("claude",)),),
        ((),),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage_record,))

    report = lineage_report(result, path, "1", THRESHOLDS)

    assert report.descended is True
    assert report.max_signal == 0.0  # struct/JSON fidelity untouched
    assert json.loads(report.to_json())["max_signal"] == 0.0
    assert "n/a" in report.text
    assert "0.000" not in report.text


def test_lineage_report_prints_each_roots_hull_alongside_it():
    """`attr lineage`'s text output prints the hull span alongside the root
    (Task 12) -- one root with real survivors gets a real span, a root with
    nothing recorded gets `(none)`, never `0-0`."""
    path = "drafts/hull-lineage.md"
    tokens = (
        AttributedToken(
            Token("Claude", "claude", 0, 6, 1, "body", True),
            OriginRef("claude", "c1", path, 0),
        ),
        AttributedToken(
            Token("wrote", "wrote", 7, 12, 1, "body", True),
            OriginRef("claude", "c1", path, 1),
        ),
        AttributedToken(
            Token("prose", "prose", 13, 18, 1, "body", True),
            OriginRef("claude", "c2", path, 2),
        ),
        AttributedToken(
            Token("today", "today", 19, 24, 1, "body", True),
            OriginRef("claude", "c2", path, 3),
        ),
    )
    sentences = (Unit("sentence", 0, 4, "s0"),)
    file = AnalyzedFile(path, "c2", tokens, sentences, (Unit("paragraph", 0, 4, "p"),), "hash")
    lineage_record = SentenceLineage(
        path,
        0,
        (
            TaintRoot("c1", "claude", path, 0, ("claude", "wrote")),
            TaintRoot("c2", "claude", path, 0, ("prose", "today")),
        ),
        (
            (DescentSignals(0.30, 0.60, 0.60),),  # c1: measured, still holds
            (),  # c2: freshly minted, nothing measured yet
        ),
        (),
        ((0, 1), ()),  # c1's tokens survive; c2 has no descendants recorded
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage_record,))

    report = lineage_report(result, path, "1", THRESHOLDS)

    by_commit = {root.commit: root for root in report.roots}
    assert (by_commit["c1"].hull_start, by_commit["c1"].hull_end) == (0, 12)
    assert by_commit["c2"].hull_start is None
    assert by_commit["c2"].hull_end is None

    text = report.text
    assert "ROOT: c1 claude" in text and "hull=0-12" in text
    assert "ROOT: c2 claude" in text and "hull=(none)" in text

    payload = json.loads(report.to_json())
    hulls = {
        entry["commit"]: (entry["hull_start"], entry["hull_end"])
        for entry in payload["roots"]
    }
    assert hulls["c1"] == (0, 12)
    assert hulls["c2"] == (None, None)


def _locator_fixture_file():
    """Three sentences packed onto one line (line 5), one more on line 6 --
    the shape of this vault's one-paragraph-per-line Markdown, where a
    single line commonly opens several sentences."""
    path = "drafts/loc.md"

    def tok(text, start, end, line):
        return AttributedToken(
            Token(text, text.casefold(), start, end, line, "body", True),
            OriginRef("human", "h1", path, start),
        )

    tokens = (
        tok("Alpha", 0, 5, 5),
        tok("bravo", 6, 11, 5),
        tok(".", 11, 12, 5),
        tok("Charlie", 13, 20, 5),
        tok("delta", 21, 26, 5),
        tok(".", 26, 27, 5),
        tok("Echo", 28, 32, 5),
        tok("foxtrot", 33, 40, 5),
        tok(".", 40, 41, 5),
        tok("Golf", 0, 4, 6),
        tok("hotel", 5, 10, 6),
        tok(".", 10, 11, 6),
    )
    sentences = (
        Unit("sentence", 0, 3, "s0"),
        Unit("sentence", 3, 6, "s1"),
        Unit("sentence", 6, 9, "s2"),
        Unit("sentence", 9, 12, "s3"),
    )
    return AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 12, "p"),), "hash")


def test_locate_sentence_line_number_matching_nothing_still_errors():
    """Boundary case 1 (final review, item 1): unchanged -- a line number no
    sentence's token range covers is still a plain no-match error."""
    from attribution.reports import _locate_sentence

    with pytest.raises(ValueError, match="no sentence matches locator"):
        _locate_sentence(_locator_fixture_file(), "99")


def test_locate_sentence_line_number_matching_many_lists_candidates_not_ambiguous():
    """Boundary case 2 (final review, item 1): the reviewer's top item -- an
    all-digit locator matching several sentences must LIST them (index +
    preview), not raise the old bare "locator is ambiguous"."""
    from attribution.reports import _locate_sentence

    with pytest.raises(ValueError) as excinfo:
        _locate_sentence(_locator_fixture_file(), "5")
    message = str(excinfo.value)
    assert "locator is ambiguous" not in message
    assert "#0" in message
    assert "#1" in message
    assert "#2" in message
    assert "#3" not in message  # sentence 3 sits on line 6, not line 5
    assert "Alpha bravo" in message
    assert "Charlie delta" in message
    assert "Echo foxtrot" in message


def test_locate_sentence_accepts_hash_index_form():
    """Boundary case 3 (final review, item 1): the `#N` form the listing
    above hands back must itself resolve directly, with no ambiguity."""
    from attribution.reports import _locate_sentence

    file = _locator_fixture_file()
    assert _locate_sentence(file, "#0") == 0
    assert _locate_sentence(file, "#1") == 1
    assert _locate_sentence(file, "#3") == 3


def test_locate_sentence_all_digit_string_is_never_read_as_a_substring():
    """Boundary case 4 (final review, item 1, deferred minor): an all-digit
    locator can never reach the substring branch -- it is always read as a
    line number (or, with a leading #, a sentence index). A sentence whose
    rendered text is itself all-digit therefore cannot be found by
    substring search."""
    from attribution.reports import _locate_sentence

    path = "drafts/digits.md"
    tokens = (
        AttributedToken(
            Token("42", "42", 0, 2, 9, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
    )
    file = AnalyzedFile(
        path,
        "h1",
        tokens,
        (Unit("sentence", 0, 1, "s0"),),
        (Unit("paragraph", 0, 1, "p"),),
        "hash",
    )
    # "42" is read as line 42 -- which nothing covers -- never as a substring
    # search for the sentence whose rendered text happens to BE "42".
    with pytest.raises(ValueError, match="no sentence matches locator"):
        _locate_sentence(file, "42")
    # The line the token actually sits on still finds it.
    assert _locate_sentence(file, "9") == 0


def test_agent_report_default_by_paragraph_combines_multi_sentence_descent():
    """Fix round 3 (final review, item 5): `--by paragraph` is the DEFAULT,
    and `_sentence_indices` -> `_resolve_descent` max-combining across
    several sentences of one paragraph was the only untested path that
    produces a user-facing verdict. One sentence has no lineage at all (not
    descended); the other's root still holds identity -- the paragraph must
    report the second sentence's real signal, not silently drop it."""
    entries = [
        ("Human", "human", "body", "human"),
        ("prose", "human", "body", "human"),
    ]
    result = result_for(entries)
    lineage = SentenceLineage(
        "drafts/a.md",
        1,
        (TaintRoot("c1", "claude", "drafts/a.md", 1, ("prose",)),),
        ((DescentSignals(0.10, 0.30, 0.90),),),
        (),
    )
    result = replace(result, lineages=(lineage,))

    # `by` omitted entirely -- exercising the actual default, not a named one.
    rows = agent_report(
        result,
        "drafts/a.md",
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    ).splitlines()
    assert len(rows) == 1  # one paragraph spanning both sentences
    row = json.loads(rows[0])
    assert row["status"] == "descended"
    assert row["descent"] is True
    assert row["max_signal"] == 0.9
    assert row["agent_tokens"] == 0
    assert row["unknown_tokens"] == 0

    tsv = agent_report(
        result,
        "drafts/a.md",
        output="tsv",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    )
    assert "0.900" in tsv


def test_agent_report_paragraph_excludes_folded_in_apparatus_from_agent_counts():
    """Step 6a (Task 3 fallout, review finding): `tokenizer._merge_prose_free_ranges`
    folds a standalone apparatus-only paragraph -- a fenced draftnote -- into
    the adjacent prose paragraph's span, so that paragraph's `end_token` now
    reaches into the draftnote. `_unit_rows` computed `agent_tokens`/
    `unknown_tokens` over the raw span with no submitted-bucket filter, unlike
    `audit()`/`worklist()`, which gate every token through `_included()` --
    so an LLM-authored draftnote token got counted as the paragraph's own
    taint and a clean human paragraph next to LLM scratch notes reported as
    tainted/mixed, in `agent_report`'s default `by="paragraph"` mode."""
    entries = [
        ("Human", "human", "body", "human"),
        ("wrote", "human", "body", "human"),
        ("this.", "human", "body", "human"),
        ("scratch", "claude", "draftnote", "c1"),
        ("note", "claude", "draftnote", "c1"),
    ]
    result = result_for(entries)  # one paragraph spans all five tokens

    rows = agent_report(
        result,
        "drafts/a.md",
        output="jsonl",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    ).splitlines()
    assert len(rows) == 1  # the paragraph, body prose plus the folded-in draftnote
    row = json.loads(rows[0])
    assert row["agent_tokens"] == 0
    assert row["unknown_tokens"] == 0
    assert row["status"] == "human"

    tsv = agent_report(
        result,
        "drafts/a.md",
        output="tsv",
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
    )
    # Read by header name, not by position: the merge with master's
    # correctness pass inserted an `uncertain_tokens` column and shifted every
    # index after it.
    header, row_fields = (line.split("\t") for line in tsv.splitlines()[:2])
    fields = dict(zip(header, row_fields))
    assert fields["agent_tokens"] == "0"
    assert fields["status"] == "human"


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


def test_worklist_broken_lists_sentences_whose_every_root_broke():
    """A break is a falsifiable claim; broken spans are where style residue
    hides. `--broken` selects sentences whose every taint root has broken,
    labels them `broken`, and the text carries the style-check advisory
    instead of the normal-mode tier legend."""
    path = "drafts/broken.md"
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
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 2, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten", "prose")),),
        # every signal at or below threshold: broken.
        ((DescentSignals(0.20, 0.50, 0.50),),),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result,
        (path,),
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
        broken=True,
    )

    assert report.items
    assert all(item.status == "broken" for item in report.items)
    assert report.items[0].descent is False
    assert report.items[0].hull_start is None
    assert report.items[0].hull_end is None
    assert "rewritten -- style check advised (see style_arbiter.py)" in report.text
    assert "TIERS:" not in report.text


def test_worklist_broken_is_empty_when_the_root_still_holds():
    """A sentence whose root still holds identity must not appear under
    `--broken` -- it has not been rewritten clean, only descended."""
    path = "drafts/live.md"
    tokens = (
        AttributedToken(
            Token("Rewritten", "rewritten", 0, 9, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (TaintRoot("c1", "claude", path, 0, ("rewritten",)),),
        ((DescentSignals(0.30, 0.60, 0.60),),),  # still holds identity
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result,
        (path,),
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
        broken=True,
    )

    assert report.items == ()
    # The advisory line still prints even when nothing currently qualifies --
    # it names the flag's purpose, not a per-item count.
    assert "rewritten -- style check advised" in report.text


def test_worklist_broken_requires_every_root_broken_not_just_one():
    """Two roots on one sentence, only one broken -- the sentence still
    carries live machine wording via the surviving root, so it must NOT
    appear in `--broken`."""
    path = "drafts/partial.md"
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
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 2, "p"),), "hash")
    lineage = SentenceLineage(
        path,
        0,
        (
            TaintRoot("c1", "claude", path, 0, ("rewritten",)),
            TaintRoot("c2", "codex", path, 0, ("prose",)),
        ),
        (
            (DescentSignals(0.20, 0.50, 0.50),),  # c1: broken
            (DescentSignals(0.30, 0.60, 0.60),),  # c2: still live
        ),
        (),
    )
    result = AnalysisResult("tip", (file,), (), (), (lineage,))

    report = worklist(
        result,
        (path,),
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
        broken=True,
    )

    assert report.items == ()


def test_worklist_broken_skips_sentences_with_no_lineage_record():
    """No lineage record at all is not evidence of a break -- it is reported
    as nothing, never surfaced under `--broken`."""
    path = "drafts/nolineage.md"
    tokens = (
        AttributedToken(
            Token("Human", "human", 0, 5, 1, "body", True),
            OriginRef("human", "h1", path, 0),
        ),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(path, "h1", tokens, sentences, (Unit("paragraph", 0, 1, "p"),), "hash")
    result = AnalysisResult("tip", (file,), (), (), ())

    report = worklist(
        result,
        (path,),
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
        broken=True,
    )

    assert report.items == ()


def test_worklist_broken_flag_is_carried_in_report_shape():
    result = AnalysisResult("tip", (), (), ())
    normal = worklist(result, None, False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS)
    broken = worklist(
        result, None, False, hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS, broken=True
    )
    assert normal.to_dict()["broken"] is False
    assert broken.to_dict()["broken"] is True


def test_reports_require_explicit_configured_agent_keys():
    human_only = result_for([("human", "human", "body", "human")])

    with pytest.raises(TypeError):
        audit(human_only, ("drafts/a.md",), False)

    configured = audit(human_only, ("drafts/a.md",), False, hooked_agents=HOOKED_AGENTS)
    assert configured.to_dict()["guarantee_scope"]["hooked_agents"] == [
        "claude",
        "codex",
    ]


def test_submitted_buckets_is_the_single_prose_vocabulary():
    """Plan Global Constraint: one bucket vocabulary, not two.

    `reports._SUBMITTED_BUCKETS` and `tokenizer.PROSE_BUCKETS` were
    independently written `frozenset(("body", "proper_footnote"))` (final
    review, item 6). Two literals that must stay equal will eventually
    disagree, and the two answer the same question -- what counts as
    submitted prose -- for `audit --submitted-only` and for
    `tokenizer.prose_indices`/`lineage`'s minting alike. Identity, not
    equality, is what this asserts: a re-divergence would have to be
    deliberate.
    """
    assert _SUBMITTED_BUCKETS is PROSE_BUCKETS
    assert _SUBMITTED_BUCKETS == frozenset(("body", "proper_footnote"))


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
        output="tsv", hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS,
    )
    header, row = (line.split("\t") for line in out.splitlines()[:2])

    assert len(header) == len(row), "header and row must not misalign"
    fields = dict(zip(header, row))
    assert fields["status"] == "uncertain"
    assert fields["uncertain_tokens"] == "4"


def test_worklist_offers_uncertain_text_for_rewriting():
    report = worklist(
        result_for(UNCERTAIN_ENTRIES), ("drafts/a.md",), False,
        hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS,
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
