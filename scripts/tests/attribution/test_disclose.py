"""Layer 3: `attr disclose` -- the disclosure statement.

Fixtures are built directly (`AnalysisResult`/`AnalyzedFile`/`SentenceLineage`),
the same style `test_reports.py::result_for` and `test_runs.py`'s local
builders use -- `disclose()` is a pure function over an already-computed
`AnalysisResult`, so no ledger replay is needed.

On the brief's illustrative tests: they call `disclose(result)` and treat the
return value as a bare string (`text = disclose(...)`; `disclose(...) == ""`).
Every other report function in this codebase (`audit`, `worklist`, `lineage`,
`stats`, `blame`) returns a frozen dataclass carrying `.text`/`.to_json()`/
`.to_dict()`, and `cli.py` depends on exactly that shape
(`report.to_json() if as_json else report.text`) for every other command, plus
Step 4 of this task asks for `--json` support, which a bare string cannot
carry on its own. `disclose()` follows the established convention instead:
every assertion from the brief is preserved verbatim below, with one `.text`
(or `.has_story`) accessor added where the brief treated the return value as
the string/emptiness itself.
"""
import json

from attribution.disclose import AgentSession, disclose
from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    CaptureCaveat,
    CommitInfo,
    DescentSignals,
    OriginRef,
    SentenceLineage,
    TaintRoot,
    Token,
    Unit,
)

_PATH = "drafts/a.md"
_OTHER_PATH = "drafts/b.md"


def _token(text, start, agent, commit, *, index, path=_PATH, bucket="body", line=1):
    return AttributedToken(
        Token(text, text.casefold(), start, start + len(text), line, bucket, True),
        OriginRef(agent, commit, path, index),
    )


def _file(path, tokens, *, sentences=None, commit="tip"):
    n = len(tokens)
    sentences = sentences if sentences is not None else (Unit("sentence", 0, n, "s"),)
    paragraphs = (Unit("paragraph", 0, n, "p"),)
    return AnalyzedFile(path, commit, tokens, sentences, paragraphs, "hash")


def _result_with_agent_tokens():
    """A surviving claude token sits right next to an unknown token -- the
    realistic 96%-unknown-corpus shape (spec §1), where `_is_open_descent`
    (which requires zero unknown tokens too) would already read False. The
    gate must not depend on that."""
    tokens = (
        _token("Claude", 0, "claude", "c1", index=0),
        _token("wrote", 7, "claude", "c1", index=1),
        _token("this", 13, "unknown", "base", index=2),
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), ())


def _result_with_only_broken_roots():
    """Token layer is entirely human (nothing left to flag); the sentence
    still carries a taint root, and it has broken -- genuinely rewritten,
    nothing survives, but there was a story here."""
    tokens = (
        _token("Rewritten", 0, "human", "h1", index=0),
        _token("prose", 10, "human", "h1", index=1),
    )
    lineage = SentenceLineage(
        _PATH,
        0,
        (TaintRoot("c1", "claude", _PATH, 0, ("rewritten", "prose")),),
        # every signal at/under threshold: broken.
        ((DescentSignals(0.20, 0.50, 0.50),),),
        (),
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), (), (lineage,))


def _result_with_only_live_root():
    """Same token-clean shape as above, but the root's identity still holds
    -- surviving machine wording with no trace at the token layer at all."""
    tokens = (
        _token("Rewritten", 0, "human", "h1", index=0),
        _token("prose", 10, "human", "h1", index=1),
    )
    lineage = SentenceLineage(
        _PATH,
        0,
        (TaintRoot("c1", "claude", _PATH, 0, ("rewritten", "prose")),),
        # vocabulary still holds (0.90 > 0.50): identity persists, live.
        ((DescentSignals(0.10, 0.30, 0.90),),),
        (),
        ((0, 1),),  # both tokens survive -- a real hull span
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), (), (lineage,))


def _result_with_no_agent_tokens():
    tokens = (
        _token("Human", 0, "human", "h1", index=0),
        _token("prose", 10, "human", "h1", index=1),
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), ())


def _result_with_one_storied_file_and_one_clean_file():
    storied = _file(
        _PATH,
        (
            _token("Claude", 0, "claude", "c1", index=0, path=_PATH),
            _token("wrote", 7, "claude", "c1", index=1, path=_PATH),
        ),
    )
    clean = _file(
        _OTHER_PATH,
        (_token("Human", 0, "human", "h1", index=0, path=_OTHER_PATH),),
    )
    return AnalysisResult("tip", (storied, clean), (), ())


def test_disclosure_states_the_paste_gap():
    """The claim is bounded by what capture can see; say so, or it overstates."""
    text = disclose(_result_with_agent_tokens()).text
    assert "hooked agent" in text
    assert "pasted" in text.lower()


def test_disclosure_states_the_ideation_boundary():
    text = disclose(_result_with_agent_tokens()).text
    assert "ideation" in text.lower() or "conversation" in text.lower()


def test_disclosure_gate_is_not_open_descent():
    """`_is_open_descent` requires a token-clean sentence; this fixture is
    token-clean (nothing survives at the token layer) but the gate must fire
    on the broken root itself, not on any descent-tier status."""
    text = disclose(_result_with_only_broken_roots()).text
    assert "broken" in text.lower()


def test_disclosure_gate_fires_on_a_live_root_alone():
    """Neither an agent token nor a broken root -- only a live one. The gate
    must fire on this by itself, the way §7b's three-clause gate says."""
    report = disclose(_result_with_only_live_root())
    assert report.has_story
    assert report.text != ""
    assert f"{_PATH}:0-15" in report.text


def test_disclosure_gate_fires_on_agent_tokens_even_when_not_open_descent():
    """The common real-corpus case: a known-agent token beside an unknown
    one. `_is_open_descent` would read False here (unknown_tokens != 0);
    disclosure must not inherit that blind spot."""
    report = disclose(_result_with_agent_tokens())
    assert report.has_story
    assert report.known_agent_tokens == 2
    assert report.agent_totals == {"claude": 2}


def test_disclosure_with_no_story_still_states_the_scope_and_the_limits():
    """Spec §11 requires the paste gap and the ideation boundary to appear IN
    THE OUTPUT, and `has_story=False` is precisely the paste-gap scenario:
    prose pasted out of a chat window is captured and recorded HUMAN, so no
    root is minted and the token layer reads clean. Printing nothing at all
    there is the one rendering a reader can only take one way -- "this draft
    contains no undisclosed machine text" -- which is the inference §11
    exists to block (final review, item 3).

    `to_json()` was always correct (it carries `limits` and `has_story`
    unconditionally); only the text renderer was silent.
    """
    report = disclose(_result_with_no_agent_tokens())
    assert report.has_story is False
    text = report.text
    assert text != ""
    assert _PATH in text
    assert "tip" in text
    assert "no hooked-agent contribution is recorded" in text.lower()
    assert "pasted" in text.lower()
    assert "ideation" in text.lower()


def test_disclosure_scopes_per_file_and_per_project():
    """A path argument is the per-file statement; `None` (the vault-wide
    default) is the per-project statement -- the same convention `audit()`/
    `worklist()` already use for `--all` vs. a single path."""
    result = _result_with_one_storied_file_and_one_clean_file()

    file_report = disclose(result, (_OTHER_PATH,))
    assert file_report.has_story is False
    # Scoped to the clean file, the no-story rendering names THAT file, not
    # the storied one -- the scope line is what makes the statement readable
    # as being about a particular draft.
    assert _OTHER_PATH in file_report.text
    assert _PATH not in file_report.text
    assert "no hooked-agent contribution is recorded" in file_report.text.lower()

    project_report = disclose(result, None)
    assert project_report.has_story is True
    assert project_report.paths == (_PATH, _OTHER_PATH)


def test_disclosure_json_always_has_a_stable_shape():
    payload = json.loads(disclose(_result_with_no_agent_tokens()).to_json())
    assert payload["has_story"] is False
    assert payload["paths"] == [_PATH]
    assert payload["live_spans"] == []
    assert payload["broken_spans"] == []
    assert "paste_gap" in payload["limits"]
    assert "ideation_boundary" in payload["limits"]

    storied_payload = json.loads(disclose(_result_with_agent_tokens()).to_json())
    assert storied_payload["has_story"] is True
    assert storied_payload["known_agent_tokens"] == 2


def test_disclosure_lists_broken_spans_with_the_style_check_pointer():
    report = disclose(_result_with_only_broken_roots())
    assert "attr worklist --broken" in report.text
    assert f"{_PATH}:0-15" in report.text
    assert len(report.broken_spans) == 1


def test_disclosure_reports_unknown_tokens_without_a_threshold():
    """The token-layer counts quoted here (known-agent, unknown) must never
    be threshold-gated -- only the Layer 2 live/broken sections may be."""
    report = disclose(_result_with_agent_tokens())
    assert report.unknown_tokens == 1
    assert report.known_agent_tokens == 2


def _result_with_freshly_minted_root_not_yet_rewritten():
    """Regression for the shipped double-count bug: an ordinary, unedited,
    agent-authored sentence -- the most common shape in this vault -- pairs a
    live agent token with a live `SentenceLineage` for the SAME sentence.
    Every earlier fixture avoided this exact pairing (agent-token fixtures
    pass empty `lineages`; live-lineage fixtures use all-`human` tokens),
    which is why `live_spans = tuple(item for item in live_report.items if
    item.hull_start is not None)` shipped without anything catching that
    `_work_item` computes a real hull for a `tainted` item too."""
    tokens = (
        _token("Claude", 0, "claude", "c1", index=0),
        _token("wrote", 7, "claude", "c1", index=1),
    )
    lineage = SentenceLineage(
        _PATH,
        0,
        (TaintRoot("c1", "claude", _PATH, 0, ("claude", "wrote")),),
        ((),),  # freshly minted: empty frontier, never broken -- live
        (),
        ((0, 1),),  # the root's own (still-surviving) tokens are its descendants
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), (), (lineage,))


def _result_with_sessions():
    tokens = (
        _token("Claude", 0, "claude", "c1", index=0),
        _token("wrote", 7, "claude", "c1", index=1),
    )
    commits = (
        CommitInfo("baseline", "2026-01-01T00:00:00Z", "unknown", "baseline"),
        CommitInfo("c1", "2026-02-01T00:00:00Z", "claude", "hook"),
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), commits, ())


def _result_with_a_capture_caveat():
    tokens = (
        _token("Claude", 0, "claude", "c1", index=0),
        _token("wrote", 7, "claude", "c1", index=1),
    )
    caveat = CaptureCaveat("cw1", "watcher", "codex", (_PATH,))
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), (caveat,))


def test_disclosure_does_not_double_count_an_unedited_agent_sentence():
    """The finding this regresses: a `tainted` `WorkItem` (agent tokens
    present) also carries a real hull span, so filtering `live_spans` on
    `hull_start is not None` alone put the same sentence under both TOKEN
    TOTALS and "surviving machine wording not visible above" -- and that
    section's own header promises "no token itself reads as agent-authored",
    which was false for the entry it printed. Only `status == "descended"`
    belongs there."""
    report = disclose(_result_with_freshly_minted_root_not_yet_rewritten())

    assert report.known_agent_tokens == 2
    assert report.live_spans == ()

    text = report.text
    assert f"{_PATH}:0-12" not in text
    assert "none currently measured" in text


def test_disclosure_lists_agent_sessions_from_commit_info():
    """Spec §7b's fifth assembled component -- agent sessions and commits
    (`CommitInfo`) -- distinct from `ledger_tip` and from the caveat-scoped
    commit mentions, which only ever surface degraded-confidence commits."""
    report = disclose(_result_with_sessions())

    assert report.sessions == (
        AgentSession("claude", "c1", "2026-02-01T00:00:00Z", "hook"),
    )
    text = report.text
    assert "AGENT SESSIONS" in text
    assert "claude" in text
    assert "c1" in text
    assert "2026-02-01T00:00:00Z" in text
    assert "hook" in text


def test_disclosure_sessions_are_empty_and_labelled_none_without_commit_info():
    """A fixture with agent tokens but no populated `CommitInfo` cannot
    fabricate a session row -- absence of data reads as absence, not as a
    session that didn't happen to get mentioned."""
    report = disclose(_result_with_agent_tokens())
    assert report.sessions == ()
    lines = report.text.splitlines()
    header = lines.index("AGENT SESSIONS (commits currently touching this scope -- agent, "
                          "commit, when, how captured):")
    assert lines[header + 1] == "  none"


def test_disclosure_renders_capture_gaps_when_present():
    """Capture gaps are where the statement admits it cannot see -- load-
    bearing for its honesty, and previously untested end to end."""
    report = disclose(_result_with_a_capture_caveat())

    assert report.caveats  # sanity: the caveat was actually picked up
    text = report.text
    assert "CAPTURE GAPS:" in text
    assert "watcher commit cw1 (codex) covers drafts/a.md" in text


def test_disclosure_capture_gaps_header_shows_none_when_absent():
    """A reader must be able to tell "no gaps" from "this statement doesn't
    check for gaps" -- the header always prints, with an explicit placeholder
    when there is nothing to report, matching the other two body sections."""
    report = disclose(_result_with_agent_tokens())
    assert report.caveats == ()
    lines = report.text.splitlines()
    header = lines.index("CAPTURE GAPS:")
    assert lines[header + 1] == "  none"


def _result_with_a_broken_root_over_surviving_agent_tokens():
    """The unsafe shape Critical 1 names: every minted root has broken, so
    the sentence is selected by `worklist(broken=True)` and lands in the
    REWRITTEN section -- yet claude bytes still survive it at the token
    layer, alongside an unresolved-origin one.

    Two ordinary routes reach this in the real engine: a sub-floor agent
    insertion into an already-broken sentence (pinned end-to-end by
    `test_descent_integration.py::test_broken_worklist_can_include_a_sentence
    _with_surviving_agent_tokens`), and a bare sentence split, which breaks
    the tail clause's lineage against a root-sized denominator without one
    word of its wording changing (spec §4.1's recorded split caveat).
    """
    tokens = (
        _token("Verbatim", 0, "claude", "c1", index=0),
        _token("machine", 9, "claude", "c1", index=1),
        _token("prose", 17, "unknown", "base", index=2),
    )
    lineage = SentenceLineage(
        _PATH,
        0,
        (TaintRoot("c1", "claude", _PATH, 0, ("verbatim", "machine", "prose")),),
        # every signal at/under threshold: broken.
        ((DescentSignals(0.20, 0.50, 0.50),),),
        (),
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), (), (lineage,))


def test_rewritten_section_never_presents_surviving_machine_bytes_as_rewritten():
    """`attr disclose` is the one output whose whole purpose is to be read as
    a statement about the author's text. A broken root is a claim about
    WORDING, not a guarantee the span is token-clean, so the section must not
    make the positive claim "no longer machine-authored" over a span that
    still holds verbatim machine bytes (final review, item 1).

    `attr worklist --broken` survives the same fact because its rows carry an
    `agent_tokens` column; `disclose` dropped it, hiding surviving agent
    tokens at exactly the layer meant for a supervisor. Over-attribution is
    the safe error here; silence about surviving bytes is the unsafe one.
    """
    report = disclose(_result_with_a_broken_root_over_surviving_agent_tokens())
    assert len(report.broken_spans) == 1
    item = report.broken_spans[0]
    assert item.agent_tokens == 2 and item.unknown_tokens == 1

    text = report.text
    # The false claim must be gone...
    assert "no longer counts as machine-authored" not in text
    # ...and the surviving bytes must be visible on the row itself.
    assert "2 agent tokens still present" in text
    assert "1 unresolved-origin token" in text


def test_rewritten_rows_stay_bare_when_nothing_survives_them():
    """The counterpart: a genuinely token-clean broken span carries no
    annotation, so the annotation means something when it appears."""
    report = disclose(_result_with_only_broken_roots())
    assert report.broken_spans[0].agent_tokens == 0
    text = report.text
    assert f"\n  {_PATH}:0-15\n" in text
    assert "tokens still present" not in text


def _result_with_a_live_root_that_has_measured_nothing():
    """A token-clean sentence whose live root has no recorded descendants --
    a freshly minted root that has measured nothing yet, or a hand-built
    `SentenceLineage` predating descendant tracking (`descendants` carries a
    default of `()` for exactly that reason). `_sentence_hull` answers
    `(None, None)` here, by design."""
    tokens = (
        _token("Rewritten", 0, "human", "h1", index=0),
        _token("prose", 10, "human", "h1", index=1),
    )
    lineage = SentenceLineage(
        _PATH,
        0,
        (TaintRoot("c1", "claude", _PATH, 0, ("rewritten", "prose")),),
        ((DescentSignals(0.10, 0.30, 0.90),),),
        (),
    )
    return AnalysisResult("tip", (_file(_PATH, tokens),), (), (), (lineage,))


def test_a_live_span_with_no_measured_hull_renders_as_none_not_as_zero():
    """`(None, None)` interpolated raw reads as the literal text
    `drafts/a.md:None-None`. `reports._format_hull` exists for exactly this
    case and every other text renderer already routes through it (final
    review, item 7)."""
    report = disclose(_result_with_a_live_root_that_has_measured_nothing())
    assert report.live_spans and report.live_spans[0].hull_start is None
    assert f"{_PATH}:(none)" in report.text
    assert "None-None" not in report.text
