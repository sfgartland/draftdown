"""Layer 1 forensic: contiguous same-origin agent token runs.

A run is the maximal span of *consecutive* tokens in `file.tokens` sharing
one non-human, non-unknown origin. Grouping is a pure token-layer fact --
`file.sentences`/`file.paragraphs` are never consulted, so a run may cross
sentence and paragraph boundaries freely.

The motivating use is watermark detection. Each run carries a ledger byte
pointer -- `(current span, origin_commit, origin_path)` -- not a `norms`
field: `tokenizer.tokenize` lowercases and strips norms for lexical
matching, which makes them useless as input to a detector that needs the
exact surface bytes. Recover those bytes from the ledger at
`origin_commit`/`origin_path`, or from the current file's text at
`[start, end)`. See `WATERMARK_CAVEATS` for what a run may and may not be
used to claim.
"""
from __future__ import annotations

from dataclasses import dataclass

from attribution.config import RESERVED_AGENT_STATES
from attribution.models import AnalysisResult, AnalyzedFile, TokenSequence

# The one agent-state vocabulary (`config.RESERVED_AGENT_STATES`), not a local
# copy: Layer 1 still takes no `Config` instance and still decides "is this an
# agent" from the token layer alone, but the *list* of states that are not an
# agent has to be shared or it drifts.  It already did: `uncertain` was added
# as a third reserved state and a hardcoded pair here would have emitted
# `origin_agent="uncertain"` runs, contradicting this module's own docstring
# and the watermark framing it is built on.
_NON_AGENT_STATES = RESERVED_AGENT_STATES

WATERMARK_CAVEATS = (
    "watermark detection is a statistical test over a RUN of tokens (order "
    "tens, not one) -- a single token proves nothing either way.",
    "it requires the provider's detection key, and only works at all if "
    "that provider watermarked its output in the first place.",
    "it degrades under heavy interleaved revision, which breaks the "
    "green-list seeding context the detector depends on.",
    "absence of a watermark is never evidence of human authorship.",
)


@dataclass(frozen=True)
class AgentRun:
    """A maximal contiguous run of tokens sharing one agent origin.

    `start`/`end` are character offsets into the *current* file's text
    (`Token.start`/`Token.end`) -- a pointer to the current span, not a copy
    of the text. `origin_commit`/`origin_path` locate the original bytes in
    the shadow ledger.
    """

    path: str
    start: int
    end: int
    token_count: int
    origin_agent: str
    origin_commit: str
    origin_path: str


def agent_runs(result: AnalysisResult, min_tokens: int = 0) -> tuple[AgentRun, ...]:
    """Maximal contiguous same-origin agent runs, across every file in `result`.

    A run continues only while consecutive tokens share the same
    `(origin.agent, origin.commit, origin.path)` triple *and* that agent is
    not `human`/`unknown` -- human and unknown spans carry no single agent
    origin to point a watermark test at.

    `min_tokens` is a caller-supplied display filter, not a materiality
    threshold: this layer carries none. It defaults to 0, keeping every run.
    """
    runs: list[AgentRun] = []
    for file in result.files:
        runs.extend(_file_runs(file))
    if min_tokens:
        runs = [run for run in runs if run.token_count >= min_tokens]
    return tuple(runs)


def _file_runs(file: AnalyzedFile) -> list[AgentRun]:
    runs: list[AgentRun] = []
    tokens: TokenSequence = file.tokens
    run_start: int | None = None
    run_key: tuple[str, str, str] | None = None

    for index, attributed in enumerate(tokens):
        origin = attributed.origin
        current_key = (
            None
            if origin.agent in _NON_AGENT_STATES
            else (origin.agent, origin.commit, origin.path)
        )
        if run_key is not None and current_key != run_key:
            runs.append(_close_run(file.path, tokens, run_start, index, run_key))
            run_start = None
            run_key = None
        if current_key is not None and run_key is None:
            run_start = index
            run_key = current_key

    if run_key is not None:
        runs.append(_close_run(file.path, tokens, run_start, len(tokens), run_key))
    return runs


def _close_run(
    path: str,
    tokens: TokenSequence,
    start_index: int,
    end_index: int,
    key: tuple[str, str, str],
) -> AgentRun:
    agent, commit, origin_path = key
    first_token = tokens[start_index].token
    last_token = tokens[end_index - 1].token
    return AgentRun(
        path,
        first_token.start,
        last_token.end,
        end_index - start_index,
        agent,
        commit,
        origin_path,
    )
