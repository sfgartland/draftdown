"""Immutable records shared by Palimpsest analysis and reports."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Token:
    """`start`/`end` are zero-based, end-exclusive Python Unicode code-point
    indices into `TokenizedDocument.text` — not UTF-8 byte offsets."""

    text: str
    norm: str
    start: int
    end: int
    line: int
    bucket: str
    lexical: bool


@dataclass(frozen=True)
class Unit:
    kind: str
    start_token: int
    end_token: int
    norm_hash: str


@dataclass(frozen=True)
class TokenizedDocument:
    text: str
    tokens: tuple[Token, ...]
    sentences: tuple[Unit, ...]
    paragraphs: tuple[Unit, ...]


@dataclass(frozen=True)
class SourceRef:
    agent: str
    commit: str
    path: str
    token_index: int


@dataclass(frozen=True)
class OriginRef:
    agent: str
    commit: str
    path: str
    token_index: int
    candidates: tuple[SourceRef, ...] = ()


@dataclass(frozen=True)
class AttributedToken:
    token: Token
    origin: OriginRef


TokenSequence = tuple[AttributedToken, ...]


@dataclass(frozen=True)
class AnalyzedFile:
    path: str
    commit: str
    tokens: TokenSequence
    sentences: tuple[Unit, ...]
    paragraphs: tuple[Unit, ...]
    content_sha256: str

    def plain_tokens(self) -> tuple[Token, ...]:
        """The underlying `Token`s, for helpers that read only the token layer."""
        return tuple(attributed.token for attributed in self.tokens)


@dataclass(frozen=True)
class CommitInfo:
    commit: str
    authored_at: str
    agent: str
    capture: str


@dataclass(frozen=True)
class CaptureCaveat:
    commit: str
    capture: str
    agent: str
    paths: tuple[str, ...]


@dataclass(frozen=True)
class DescentSignals:
    """The three spec §6.2 signals, each in [0, 1], measured against one root."""

    survival: float
    edit_similarity: float
    vocabulary: float

    def dominates(self, other: "DescentSignals") -> bool:
        """True when self breaks under every threshold set that breaks other.

        Used to prune the stored frontier: a triple that is componentwise
        less-or-equal than another makes the larger one redundant for the
        sticky break test.
        """
        return (
            self.survival <= other.survival
            and self.edit_similarity <= other.edit_similarity
            and self.vocabulary <= other.vocabulary
        )


@dataclass(frozen=True)
class TaintRoot:
    """One origin group's lexical tokens, anchored at the commit and agent
    that authored them (spec §4).

    `norms` is every lexical token of the group -- content and function words
    alike, since TER needs the function words to judge structure -- not the
    whole containing sentence. `path` is the sentence's home at the moment the
    root was minted; for a copied group it names where the copy landed, not
    necessarily where the tokens were first authored, so it may name a state
    that never existed verbatim at that path.
    """

    commit: str
    agent: str
    path: str
    sentence_index: int
    norms: tuple[str, ...]


@dataclass(frozen=True)
class AncestorRef:
    commit: str
    agent: str
    path: str
    norms: tuple[str, ...]


@dataclass(frozen=True)
class SentenceLineage:
    path: str
    sentence_index: int
    roots: tuple[TaintRoot, ...]
    frontiers: tuple[tuple[DescentSignals, ...], ...]
    ancestry: tuple[AncestorRef, ...]
    # Last, with a default, so existing positional constructions keep working
    # (mirrors `AnalysisResult.lineages`). Parallel to `roots`: the surviving
    # current-token indices descending from each root's own tokens.
    descendants: tuple[tuple[int, ...], ...] = ()


@dataclass(frozen=True)
class AnalysisResult:
    ledger_tip: str
    files: tuple[AnalyzedFile, ...]
    commits: tuple[CommitInfo, ...]
    caveats: tuple[CaptureCaveat, ...]
    # Last, with a default, so existing positional constructions keep working.
    lineages: tuple[SentenceLineage, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(), ensure_ascii=False, separators=(",", ":"), sort_keys=True
        )
