"""Layer 1 forensic: contiguous same-origin agent token runs.

These tests build `AnalysisResult`/`AnalyzedFile` fixtures directly (the same
style as `test_reports.py::result_for`) rather than replaying a ledger --
`agent_runs` is a pure function of the token layer, so that is all it needs.
"""
import dataclasses

from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    OriginRef,
    Token,
    Unit,
)
from attribution.runs import AgentRun, WATERMARK_CAVEATS, agent_runs

_PATH = "drafts/a.md"


def _token(text: str, start: int, agent: str, commit: str, path: str, index: int):
    return AttributedToken(
        Token(text, text.casefold(), start, start + len(text), 1, "body", True),
        OriginRef(agent, commit, path, index),
    )


def _file(
    path: str,
    tokens: tuple[AttributedToken, ...],
    *,
    sentences: tuple[Unit, ...] | None = None,
    commit: str = "tip",
) -> AnalyzedFile:
    n = len(tokens)
    sentences = sentences if sentences is not None else (Unit("sentence", 0, n, "s"),)
    paragraphs = (Unit("paragraph", 0, n, "p"),)
    return AnalyzedFile(path, commit, tokens, sentences, paragraphs, "hash")


def _result(files: tuple[AnalyzedFile, ...]) -> AnalysisResult:
    return AnalysisResult("tip", files, (), ())


def _spaced_tokens(words: list[tuple[str, str, str]], path: str = _PATH):
    """Build tokens for `[(text, agent, commit), ...]`, one space apart."""
    tokens = []
    pos = 0
    for index, (text, agent, commit) in enumerate(words):
        tokens.append(_token(text, pos, agent, commit, path, index))
        pos += len(text) + 1
    return tuple(tokens)


def _result_with_agent_span():
    """human, 6 consecutive claude tokens (one commit), human."""
    words = [
        ("h0", "human", "human-1"),
        ("c0", "claude", "claude-1"),
        ("c1", "claude", "claude-1"),
        ("c2", "claude", "claude-1"),
        ("c3", "claude", "claude-1"),
        ("c4", "claude", "claude-1"),
        ("c5", "claude", "claude-1"),
        ("h1", "human", "human-1"),
    ]
    return _result((_file(_PATH, _spaced_tokens(words)),))


def _result_with_agent_span_across_two_sentences():
    """Same 6-token claude run, but a sentence boundary falls inside it."""
    words = [
        ("h0", "human", "human-1"),
        ("c0", "claude", "claude-1"),
        ("c1", "claude", "claude-1"),
        ("c2", "claude", "claude-1"),
        ("c3", "claude", "claude-1"),
        ("c4", "claude", "claude-1"),
        ("c5", "claude", "claude-1"),
        ("h1", "human", "human-1"),
    ]
    tokens = _spaced_tokens(words)
    # index 4 (c3) is where the second sentence starts -- squarely inside
    # the 6-token agent run (indices 1..6).
    sentences = (Unit("sentence", 0, 4, "s0"), Unit("sentence", 4, 8, "s1"))
    return _result((_file(_PATH, tokens, sentences=sentences),))


def test_runs_group_consecutive_tokens_of_one_origin():
    runs = agent_runs(_result_with_agent_span())
    assert len(runs) == 1
    assert runs[0].token_count == 6


def test_runs_cross_sentence_boundaries():
    """A run is a token-layer fact; sentence edges do not break it."""
    runs = agent_runs(_result_with_agent_span_across_two_sentences())
    assert len(runs) == 1
    assert runs[0].token_count == 6


def test_runs_carry_ledger_pointers_not_norms():
    """Watermark tests need surface bytes; norms are casefolded and stripped."""
    run = agent_runs(_result_with_agent_span())[0]
    assert run.origin_commit and run.origin_path
    assert not hasattr(run, "norms")


def test_agent_run_fields_are_exactly_the_ledger_pointer_contract():
    names = {field.name for field in dataclasses.fields(AgentRun)}
    assert names == {
        "path",
        "start",
        "end",
        "token_count",
        "origin_agent",
        "origin_commit",
        "origin_path",
    }


def test_runs_start_end_are_token_character_offsets():
    """`start`/`end` come from `Token.start`/`end`, not a token-index count."""
    words = [("human0000", "human", "h1"), ("c0", "claude", "claude-1")]
    tokens = _spaced_tokens(words)
    result = _result((_file(_PATH, tokens),))

    runs = agent_runs(result)

    assert len(runs) == 1
    expected_start = tokens[1].token.start
    expected_end = tokens[1].token.end
    assert (runs[0].start, runs[0].end) == (expected_start, expected_end)
    assert runs[0].start != 1  # not the token index


def test_runs_break_on_agent_change():
    words = [
        ("a0", "claude", "c1"),
        ("a1", "claude", "c1"),
        ("b0", "codex", "x1"),
        ("b1", "codex", "x1"),
    ]
    runs = agent_runs(_result((_file(_PATH, _spaced_tokens(words)),)))
    assert [(r.origin_agent, r.token_count) for r in runs] == [
        ("claude", 2),
        ("codex", 2),
    ]


def test_runs_break_on_commit_change_within_same_agent():
    """Two separate captures by the same agent are two runs, not one.

    Merging them would point a watermark test at bytes from two different
    ledger commits under a single origin_commit -- a wrong pointer.
    """
    words = [
        ("a0", "claude", "c1"),
        ("a1", "claude", "c1"),
        ("a2", "claude", "c2"),
    ]
    runs = agent_runs(_result((_file(_PATH, _spaced_tokens(words)),)))
    assert [(r.origin_commit, r.token_count) for r in runs] == [
        ("c1", 2),
        ("c2", 1),
    ]


def test_runs_break_on_path_change_within_same_agent_and_commit():
    """A path change breaks a run even when agent and commit stay fixed.

    `_file_runs` groups on the full `(origin.agent, origin.commit,
    origin.path)` triple -- the two tests directly above cover the agent
    and commit legs, but nothing exercised the path leg on its own (Task
    14's review). The code is already correct; this only pins it. Uses
    `_token` directly rather than `_spaced_tokens`, since the latter shares
    one `origin_path` across every word it builds.
    """
    token_a = _token("a0", 0, "claude", "c1", "drafts/original.md", 0)
    token_b = _token("a1", 3, "claude", "c1", "drafts/other.md", 1)
    runs = agent_runs(_result((_file(_PATH, (token_a, token_b)),)))
    assert [(r.origin_path, r.token_count) for r in runs] == [
        ("drafts/original.md", 1),
        ("drafts/other.md", 1),
    ]


def test_runs_exclude_human_and_unknown_tokens():
    words = [
        ("h0", "human", "human-1"),
        ("u0", "unknown", "baseline"),
        ("c0", "claude", "claude-1"),
    ]
    runs = agent_runs(_result((_file(_PATH, _spaced_tokens(words)),)))
    assert len(runs) == 1
    assert runs[0].origin_agent == "claude"


def test_runs_exclude_uncertain_tokens():
    """`uncertain` is a capture outage, not an agent that wrote something.

    Emitting it as an `origin_agent` span would contradict this module's own
    docstring and the watermark framing built on it: there is no provider and
    no output to test for a watermark.  `_NON_AGENT_STATES` is
    `config.RESERVED_AGENT_STATES`, so the third state was covered the moment
    it was added rather than needing a second edit here.
    """
    words = [
        ("h0", "human", "human-1"),
        ("x0", "uncertain", "gap-1"),
        ("x1", "uncertain", "gap-1"),
        ("c0", "claude", "claude-1"),
    ]
    runs = agent_runs(_result((_file(_PATH, _spaced_tokens(words)),)))
    assert [run.origin_agent for run in runs] == ["claude"]


def test_runs_empty_when_no_agent_tokens():
    words = [("h0", "human", "human-1"), ("u0", "unknown", "baseline")]
    runs = agent_runs(_result((_file(_PATH, _spaced_tokens(words)),)))
    assert runs == ()


def test_runs_min_tokens_filters_short_runs_only():
    words = [
        ("a0", "claude", "c1"),
        ("a1", "claude", "c1"),
        ("h0", "human", "h1"),
        ("b0", "codex", "x1"),
        ("b1", "codex", "x1"),
        ("b2", "codex", "x1"),
    ]
    result = _result((_file(_PATH, _spaced_tokens(words)),))

    assert len(agent_runs(result, min_tokens=0)) == 2
    filtered = agent_runs(result, min_tokens=3)
    assert len(filtered) == 1
    assert filtered[0].origin_agent == "codex"


def test_runs_span_multiple_files():
    words_a = [("a0", "claude", "c1")]
    words_b = [("b0", "codex", "x1")]
    result = _result(
        (
            _file("drafts/a.md", _spaced_tokens(words_a, "drafts/a.md")),
            _file("drafts/b.md", _spaced_tokens(words_b, "drafts/b.md")),
        )
    )
    runs = agent_runs(result)
    assert {r.path for r in runs} == {"drafts/a.md", "drafts/b.md"}


def test_runs_origin_path_can_differ_from_current_path_on_a_cross_file_copy():
    """origin_path locates the source bytes in the ledger, not the current file."""
    token = _token("c0", 0, "claude", "claude-1", "drafts/original.md", 0)
    result = _result((_file("drafts/copy.md", (token,)),))
    run = agent_runs(result)[0]
    assert run.path == "drafts/copy.md"
    assert run.origin_path == "drafts/original.md"


def test_watermark_caveats_cover_the_four_documented_properties():
    text = " ".join(WATERMARK_CAVEATS).lower()
    assert "provider" in text and "key" in text
    assert "run" in text  # a run of tokens, not one token
    assert "interleaved" in text or "revision" in text
    assert "absence" in text and "never" in text and "human" in text
