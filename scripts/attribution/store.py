"""Deterministic SQLite persistence for derived attribution graphs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    CaptureCaveat,
    CommitInfo,
    OriginRef,
    SourceRef,
    Token,
    TokenSequence,
    Unit,
)
from attribution.tokenizer import tokenize

ENGINE_VERSION = "origin-v2"


@dataclass(frozen=True)
class CacheKey:
    ledger_tip: str
    engine_version: str
    source_hash: str
    config_hash: str


def _compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _hashed_sources() -> tuple[Path, ...]:
    """Every module whose content decides what the analysis produces.

    `ENGINE_VERSION` marks deliberate semantic generations; this digest is what
    makes an *undeclared* change to the matching rules invalidate the cache on
    its own.  `_cache_matches_events` cannot cover the gap — it validates
    commits, paths, tokens and units, never origins, which is the only thing an
    engine edit alters.

    `store.py` itself stays out deliberately: the storage format does not
    change what the analysis *is*, and `_discard_incompatible_schema` is what
    evicts a cache written under an older format.
    """
    package = Path(__file__).resolve().parent
    return tuple(
        sorted(
            (
                package.parent / "draftdown.py",
                package / "engine.py",
                package / "models.py",
                package / "span_match.py",
                package / "tokenizer.py",
            )
        )
    )


def _source_hash() -> str:
    digest = hashlib.sha256()
    for source in _hashed_sources():
        digest.update(source.read_bytes())
    return digest.hexdigest()


def build_cache_key(config: Config, ledger: Ledger) -> CacheKey:
    """Return the cache identity for the exact analysis inputs in use."""
    tip = ledger.tip()
    if tip is None:
        raise RuntimeError("ledger has no tip")
    config_json = _compact_json(
        {
            "agents": config.agents,
            "exclude": config.exclude,
            "include_ignored": config.include_ignored,
            "matching": config.matching,
            "scope": config.scope,
        }
    )
    return CacheKey(
        ledger_tip=tip[0],
        engine_version=ENGINE_VERSION,
        source_hash=_source_hash(),
        config_hash=hashlib.sha256(config_json.encode("utf-8")).hexdigest(),
    )


_SCHEMA = """
CREATE TABLE IF NOT EXISTS cache_meta (
    id INTEGER PRIMARY KEY,
    ledger_tip TEXT NOT NULL,
    engine_version TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    result_ledger_tip TEXT NOT NULL,
    UNIQUE (ledger_tip, engine_version, source_hash, config_hash)
);
CREATE TABLE IF NOT EXISTS cache_integrity (
    cache_id INTEGER PRIMARY KEY REFERENCES cache_meta(id) ON DELETE CASCADE,
    payload_sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commits (
    cache_id INTEGER NOT NULL REFERENCES cache_meta(id) ON DELETE CASCADE,
    commit_index INTEGER NOT NULL,
    commit_sha TEXT NOT NULL,
    authored_at TEXT NOT NULL,
    agent TEXT NOT NULL,
    capture TEXT NOT NULL,
    PRIMARY KEY (cache_id, commit_index)
);
CREATE TABLE IF NOT EXISTS caveats (
    cache_id INTEGER NOT NULL REFERENCES cache_meta(id) ON DELETE CASCADE,
    caveat_index INTEGER NOT NULL,
    commit_sha TEXT NOT NULL,
    capture TEXT NOT NULL,
    agent TEXT NOT NULL,
    paths_json TEXT NOT NULL,
    PRIMARY KEY (cache_id, caveat_index)
);
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    cache_id INTEGER NOT NULL REFERENCES cache_meta(id) ON DELETE CASCADE,
    file_index INTEGER NOT NULL,
    path TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    UNIQUE (cache_id, file_index),
    UNIQUE (cache_id, path)
);
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL UNIQUE REFERENCES files(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    content TEXT,
    file_json TEXT
);
CREATE TABLE IF NOT EXISTS origin_runs (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    run_index INTEGER NOT NULL,
    start_token INTEGER NOT NULL,
    token_count INTEGER NOT NULL,
    agent TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    path TEXT NOT NULL,
    origin_start INTEGER NOT NULL,
    PRIMARY KEY (snapshot_id, run_index)
);
CREATE TABLE IF NOT EXISTS candidates (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    token_index INTEGER NOT NULL,
    candidate_index INTEGER NOT NULL,
    agent TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    path TEXT NOT NULL,
    origin_token INTEGER NOT NULL,
    PRIMARY KEY (snapshot_id, token_index, candidate_index)
);
"""

# Drop order matters: children before the tables they reference.  `tokens` and
# `units` are the retired per-token generation -- kept here so opening an old
# cache still cleans them up.
_CACHE_TABLES = (
    "units",
    "tokens",
    "candidates",
    "origin_runs",
    "snapshots",
    "files",
    "caveats",
    "commits",
    "cache_integrity",
    "cache_meta",
)
_RETIRED_TABLES = ("tokens", "units")
_EXPECTED_TABLE_COLUMNS = {
    "cache_meta": frozenset(
        (
            "id",
            "ledger_tip",
            "engine_version",
            "source_hash",
            "config_hash",
            "result_ledger_tip",
        )
    ),
    "cache_integrity": frozenset(("cache_id", "payload_sha256")),
    "commits": frozenset(
        ("cache_id", "commit_index", "commit_sha", "authored_at", "agent", "capture")
    ),
    "caveats": frozenset(
        ("cache_id", "caveat_index", "commit_sha", "capture", "agent", "paths_json")
    ),
    "files": frozenset(("id", "cache_id", "file_index", "path", "commit_sha")),
    "snapshots": frozenset(
        ("id", "file_id", "path", "commit_sha", "content", "file_json")
    ),
    "origin_runs": frozenset(
        (
            "snapshot_id",
            "run_index",
            "start_token",
            "token_count",
            "agent",
            "commit_sha",
            "path",
            "origin_start",
        )
    ),
    "candidates": frozenset(
        (
            "snapshot_id",
            "token_index",
            "candidate_index",
            "agent",
            "commit_sha",
            "path",
            "origin_token",
        )
    ),
}


@dataclass(frozen=True)
class _PreparedFile:
    """One analyzed file reduced to exactly what the cache stores for it.

    Either `content` is set -- the file text, from which `tokenize` recomputes
    every token and unit, with origins carried by `runs`/`candidates` -- or
    `file_json` is set and holds the complete `AnalyzedFile` verbatim.
    """

    path: str
    commit: str
    content: str | None
    file_json: str | None
    runs: tuple[tuple[int, int, str, str, str, int], ...]
    candidates: tuple[tuple[int, int, str, str, str, int], ...]


def _gap_lf(length: int, newlines: int) -> str | None:
    """LF newlines first, remaining whitespace as next-line indentation."""
    return "\n" * newlines + " " * (length - newlines)


def _gap_crlf(length: int, newlines: int) -> str | None:
    """CRLF newlines first -- rescues Windows-line-ending files."""
    if length < 2 * newlines:
        return None
    return "\r\n" * newlines + " " * (length - 2 * newlines)


def _gap_trailing_lf(length: int, newlines: int) -> str | None:
    """Spaces before the newlines -- rescues trailing-whitespace files."""
    return " " * (length - newlines) + "\n" * newlines


# Tried in order until one candidate survives the tokenize-back check.  On the
# real corpus the first style covers 276 of 289 files, the CRLF style 11 more,
# the trailing style one; a single mixed-whitespace file takes the fallback.
_GAP_STYLES = (_gap_lf, _gap_crlf, _gap_trailing_lf)


def _render_content(tokens: TokenSequence, gap_style) -> str | None:
    """Rebuild the file text from its token stream, or None when impossible.

    The tokenizer consumes every non-whitespace character, so the text is the
    token texts plus whitespace gaps; only each gap's length and newline count
    are recoverable (from offsets and line deltas), and *gap_style* decides
    how to arrange them.  Whitespace no style can express makes the result
    differ from the original, which the tokenize-back check in `_prepare_file`
    catches; the file then takes the verbatim fallback, so a wrong guess here
    can never corrupt a cache.
    """
    parts: list[str] = []
    position = 0
    line = 1
    for item in tokens:
        token = item.token
        gap = token.start - position
        newlines = token.line - line
        if gap < 0 or newlines < 0 or newlines > gap:
            return None
        if len(token.text) != token.end - token.start:
            return None
        rendered = gap_style(gap, newlines)
        if rendered is None:
            return None
        parts.append(rendered + token.text)
        position = token.end
        line = token.line + token.text.count("\n")
    return "".join(parts)


def _origin_runs(
    tokens: TokenSequence,
) -> tuple[tuple[int, int, str, str, str, int], ...]:
    """Collapse per-token origins into maximal contiguous runs.

    A run extends while `(agent, commit, path)` is constant and the origin
    token index advances in lockstep with position.  The whole corpus's
    ~800k token origins collapse to a few thousand runs.
    """
    runs: list[list] = []
    for index, item in enumerate(tokens):
        origin = item.origin
        if runs:
            start, count, agent, commit, path, origin_start = runs[-1]
            if (agent, commit, path) == (
                origin.agent,
                origin.commit,
                origin.path,
            ) and origin.token_index - index == origin_start - start:
                runs[-1][1] = count + 1
                continue
        runs.append(
            [index, 1, origin.agent, origin.commit, origin.path, origin.token_index]
        )
    return tuple(tuple(run) for run in runs)


def _candidate_rows(
    tokens: TokenSequence,
) -> tuple[tuple[int, int, str, str, str, int], ...]:
    """Sparse conflict candidates, in their original per-token order."""
    return tuple(
        (
            token_index,
            candidate_index,
            candidate.agent,
            candidate.commit,
            candidate.path,
            candidate.token_index,
        )
        for token_index, item in enumerate(tokens)
        for candidate_index, candidate in enumerate(item.origin.candidates)
    )


def _prepare_file(file: AnalyzedFile) -> _PreparedFile:
    """Reduce *file* to content + origin runs, verified, with exact fallback.

    The compact form is only trusted when `tokenize` on the reconstructed
    content reproduces the file's tokens and units exactly -- that check is
    what makes the round trip a guarantee rather than a bet.  Any file that
    fails it (synthetic fixtures, whitespace the renderer cannot express) is
    stored verbatim as JSON instead.
    """
    expected_tokens = tuple(item.token for item in file.tokens)
    for gap_style in _GAP_STYLES:
        content = _render_content(file.tokens, gap_style)
        if content is None:
            continue
        document = tokenize(content)
        if (
            document.tokens == expected_tokens
            and document.sentences == file.sentences
            and document.paragraphs == file.paragraphs
        ):
            return _PreparedFile(
                file.path,
                file.commit,
                content,
                None,
                _origin_runs(file.tokens),
                _candidate_rows(file.tokens),
            )
    return _PreparedFile(
        file.path, file.commit, None, _compact_json(asdict(file)), (), ()
    )


def _stored_digest(
    ledger_tip: str,
    commits: tuple[CommitInfo, ...],
    caveats: tuple[CaptureCaveat, ...],
    files: tuple[_PreparedFile, ...],
) -> str:
    """Integrity digest over exactly the bytes the cache stores.

    Hashing the stored representation keeps the check linear in the few
    stored megabytes; digesting the reconstructed `AnalysisResult` JSON cost
    ~15s on the real corpus and ran on every load *and* write.
    """
    payload = [
        ledger_tip,
        [[item.commit, item.authored_at, item.agent, item.capture] for item in commits],
        [[item.commit, item.capture, item.agent, list(item.paths)] for item in caveats],
        [
            [
                item.path,
                item.commit,
                item.content,
                item.file_json,
                [list(run) for run in item.runs],
                [list(candidate) for candidate in item.candidates],
            ]
            for item in files
        ],
    ]
    return hashlib.sha256(_compact_json(payload).encode("utf-8")).hexdigest()


def _file_from_json(payload: str) -> AnalyzedFile:
    data = json.loads(payload)

    def units(items: list[dict]) -> tuple[Unit, ...]:
        return tuple(
            Unit(item["kind"], item["start_token"], item["end_token"], item["norm_hash"])
            for item in items
        )

    tokens = tuple(
        AttributedToken(
            Token(
                item["token"]["text"],
                item["token"]["norm"],
                item["token"]["start"],
                item["token"]["end"],
                item["token"]["line"],
                item["token"]["bucket"],
                bool(item["token"]["lexical"]),
            ),
            OriginRef(
                item["origin"]["agent"],
                item["origin"]["commit"],
                item["origin"]["path"],
                item["origin"]["token_index"],
                tuple(
                    SourceRef(
                        candidate["agent"],
                        candidate["commit"],
                        candidate["path"],
                        candidate["token_index"],
                    )
                    for candidate in item["origin"]["candidates"]
                ),
            ),
        )
        for item in data["tokens"]
    )
    return AnalyzedFile(
        data["path"],
        data["commit"],
        tokens,
        units(data["sentences"]),
        units(data["paragraphs"]),
    )


def _reconstruct_file(prepared: _PreparedFile) -> AnalyzedFile:
    """Recompute tokens and units from content, then apply the origin runs."""
    if prepared.file_json is not None:
        return _file_from_json(prepared.file_json)
    if prepared.content is None:
        raise ValueError("snapshot stores neither content nor explicit tokens")
    document = tokenize(prepared.content)
    total = len(document.tokens)
    candidates: dict[int, list[SourceRef]] = {}
    for token_index, _candidate_index, agent, commit, path, origin_token in (
        prepared.candidates
    ):
        candidates.setdefault(token_index, []).append(
            SourceRef(agent, commit, path, origin_token)
        )
    attributed: list[AttributedToken] = []
    covered = 0
    for start_token, token_count, agent, commit, path, origin_start in prepared.runs:
        if start_token != covered or token_count < 1 or start_token + token_count > total:
            raise ValueError("origin runs do not tile the token stream")
        for offset in range(token_count):
            index = start_token + offset
            attributed.append(
                AttributedToken(
                    document.tokens[index],
                    OriginRef(
                        agent,
                        commit,
                        path,
                        origin_start + offset,
                        tuple(candidates.pop(index, ())),
                    ),
                )
            )
        covered = start_token + token_count
    if covered != total or candidates:
        raise ValueError("origin runs do not tile the token stream")
    return AnalyzedFile(
        prepared.path,
        prepared.commit,
        tuple(attributed),
        document.sentences,
        document.paragraphs,
    )


class GraphStore:
    """A disposable, key-addressed cache for complete analysis results."""

    def __init__(self, path: Path):
        self.path = path
        self._connection: sqlite3.Connection | None = None

    def __enter__(self) -> "GraphStore":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path)
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._discard_incompatible_schema()
        self._connection.executescript(_SCHEMA)
        return self

    def _discard_incompatible_schema(self) -> None:
        """Drop a graph written under an older schema so a miss can evict it.

        The cache is disposable derived data, so discarding it is free; leaving
        it in place would make `replace()` fail against columns that no longer
        exist and take the whole report path down with it.  Checking
        `cache_meta` alone is not enough: the per-token generation kept the
        same `cache_meta` while storing entirely different payload tables, so
        every current table's columns are compared and the retired tables'
        mere presence marks the file as stale.
        """
        stale = any(
            columns and columns != expected
            for columns, expected in (
                (
                    {
                        row[1]
                        for row in self.connection.execute(
                            f"PRAGMA table_info({table})"
                        )
                    },
                    expected,
                )
                for table, expected in _EXPECTED_TABLE_COLUMNS.items()
            )
        )
        if not stale:
            existing = {
                row[0]
                for row in self.connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            stale = any(table in existing for table in _RETIRED_TABLES)
        if not stale:
            return
        with self.connection:
            for table in _CACHE_TABLES:
                self.connection.execute(f"DROP TABLE IF EXISTS {table}")
        # A dropped per-token graph leaves hundreds of megabytes of free
        # pages behind; the one-time VACUUM is what actually returns them.
        self.connection.execute("VACUUM")

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    @property
    def connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("GraphStore must be used as a context manager")
        return self._connection

    def replace(self, key: CacheKey, result: AnalysisResult) -> None:
        """Atomically replace the sole complete cached graph with *result*."""
        prepared = tuple(
            _prepare_file(file)
            for file in sorted(result.files, key=lambda item: item.path)
        )
        digest = _stored_digest(
            result.ledger_tip, result.commits, result.caveats, prepared
        )
        with self.connection:
            self.connection.execute("DELETE FROM cache_meta")
            cursor = self.connection.execute(
                """
                INSERT INTO cache_meta (
                    ledger_tip, engine_version, source_hash, config_hash, result_ledger_tip
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (*_key_values(key), result.ledger_tip),
            )
            cache_id = cursor.lastrowid
            self.connection.execute(
                """
                INSERT INTO cache_integrity (cache_id, payload_sha256)
                VALUES (?, ?)
                """,
                (cache_id, digest),
            )
            self.connection.executemany(
                """
                INSERT INTO commits (cache_id, commit_index, commit_sha, authored_at, agent, capture)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    (
                        cache_id,
                        index,
                        item.commit,
                        item.authored_at,
                        item.agent,
                        item.capture,
                    )
                    for index, item in enumerate(result.commits)
                ),
            )
            self.connection.executemany(
                """
                INSERT INTO caveats (cache_id, caveat_index, commit_sha, capture, agent, paths_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    (
                        cache_id,
                        index,
                        item.commit,
                        item.capture,
                        item.agent,
                        _compact_json(list(item.paths)),
                    )
                    for index, item in enumerate(result.caveats)
                ),
            )
            for file_index, file in enumerate(prepared):
                self._insert_file(cache_id, file_index, file)

    def _insert_file(
        self, cache_id: int, file_index: int, file: _PreparedFile
    ) -> None:
        cursor = self.connection.execute(
            """
            INSERT INTO files (cache_id, file_index, path, commit_sha) VALUES (?, ?, ?, ?)
            """,
            (cache_id, file_index, file.path, file.commit),
        )
        file_id = cursor.lastrowid
        snapshot = self.connection.execute(
            """
            INSERT INTO snapshots (file_id, path, commit_sha, content, file_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (file_id, file.path, file.commit, file.content, file.file_json),
        )
        snapshot_id = snapshot.lastrowid
        self.connection.executemany(
            """
            INSERT INTO origin_runs (
                snapshot_id, run_index, start_token, token_count,
                agent, commit_sha, path, origin_start
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                (snapshot_id, run_index, *run)
                for run_index, run in enumerate(file.runs)
            ),
        )
        self.connection.executemany(
            """
            INSERT INTO candidates (
                snapshot_id, token_index, candidate_index,
                agent, commit_sha, path, origin_token
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ((snapshot_id, *row) for row in file.candidates),
        )

    def load(self, key: CacheKey) -> AnalysisResult | None:
        """Load an intact analysis result for exactly *key*, or miss safely."""
        owns_snapshot = not self.connection.in_transaction
        try:
            if owns_snapshot:
                self.connection.execute("BEGIN")
            return self._load_verified(key)
        except (
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValueError,
            sqlite3.DatabaseError,
        ):
            return None
        finally:
            # A read-only rollback releases our snapshot without changing a
            # transaction that the caller already owned.
            if owns_snapshot and self.connection.in_transaction:
                self.connection.rollback()

    def _load_verified(self, key: CacheKey) -> AnalysisResult | None:
        meta = self.connection.execute(
            """
            SELECT id, result_ledger_tip FROM cache_meta
            WHERE ledger_tip = ? AND engine_version = ?
              AND source_hash = ? AND config_hash = ?
            ORDER BY id
            """,
            _key_values(key),
        ).fetchone()
        if meta is None:
            return None
        cache_id, ledger_tip = meta
        integrity = self.connection.execute(
            "SELECT payload_sha256 FROM cache_integrity WHERE cache_id = ?",
            (cache_id,),
        ).fetchone()
        if integrity is None:
            return None
        (payload_sha256,) = integrity
        commits = tuple(
            CommitInfo(commit, authored_at, agent, capture)
            for commit, authored_at, agent, capture in self.connection.execute(
                """
                SELECT commit_sha, authored_at, agent, capture FROM commits
                WHERE cache_id = ? ORDER BY commit_index
                """,
                (cache_id,),
            )
        )
        caveats = tuple(
            CaptureCaveat(commit, capture, agent, tuple(json.loads(paths_json)))
            for commit, capture, agent, paths_json in self.connection.execute(
                """
                SELECT commit_sha, capture, agent, paths_json FROM caveats
                WHERE cache_id = ? ORDER BY caveat_index
                """,
                (cache_id,),
            )
        )
        stored = tuple(
            self._load_prepared(snapshot_id, path, commit, content, file_json)
            for snapshot_id, path, commit, content, file_json in self.connection.execute(
                """
                SELECT snapshots.id, files.path, files.commit_sha,
                       snapshots.content, snapshots.file_json
                FROM files JOIN snapshots ON snapshots.file_id = files.id
                WHERE files.cache_id = ?
                ORDER BY files.file_index, files.path
                """,
                (cache_id,),
            )
        )
        # Verify the digest against the stored rows before paying for any
        # reconstruction; a corrupt cache must miss, never raise.
        if _stored_digest(ledger_tip, commits, caveats, stored) != payload_sha256:
            return None
        files = tuple(_reconstruct_file(item) for item in stored)
        return AnalysisResult(ledger_tip, files, commits, caveats)

    def _load_prepared(
        self,
        snapshot_id: int,
        path: str,
        commit: str,
        content: str | None,
        file_json: str | None,
    ) -> _PreparedFile:
        runs = tuple(
            tuple(row)
            for row in self.connection.execute(
                """
                SELECT start_token, token_count, agent, commit_sha, path, origin_start
                FROM origin_runs WHERE snapshot_id = ? ORDER BY run_index
                """,
                (snapshot_id,),
            )
        )
        candidates = tuple(
            tuple(row)
            for row in self.connection.execute(
                """
                SELECT token_index, candidate_index, agent, commit_sha, path, origin_token
                FROM candidates WHERE snapshot_id = ?
                ORDER BY token_index, candidate_index
                """,
                (snapshot_id,),
            )
        )
        return _PreparedFile(path, commit, content, file_json, runs, candidates)

    def clear(self) -> None:
        """Remove all derived cache rows without touching the vault or ledger."""
        with self.connection:
            self.connection.execute("DELETE FROM cache_meta")


def _key_values(key: CacheKey) -> tuple[str, str, str, str]:
    return key.ledger_tip, key.engine_version, key.source_hash, key.config_hash
