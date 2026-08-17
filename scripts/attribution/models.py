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
class AnalysisResult:
    ledger_tip: str
    files: tuple[AnalyzedFile, ...]
    commits: tuple[CommitInfo, ...]
    caveats: tuple[CaptureCaveat, ...]

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(), ensure_ascii=False, separators=(",", ":"), sort_keys=True
        )
