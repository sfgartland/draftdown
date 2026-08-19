"""Deterministic SQLite persistence for derived attribution graphs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AncestorRef,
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

ENGINE_VERSION = "origin-v3"


@dataclass(frozen=True)
class CacheKey:
    ledger_tip: str
    engine_version: str
    source_hash: str
    config_hash: str


def _compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _payload_digest(result: AnalysisResult) -> str:
    """Hash exactly the bytes `result.to_json()` would produce, without ever
    materialising that ~270 MiB string in production. This function streams
    chunks through `iterencode` to the digest. Both this function and
    `result.to_json()` use the same canonical encoding parameters
    (`ensure_ascii=False`, `(",", ":")` separators, `sort_keys=True`)."""
    digest = hashlib.sha256()
    encoder = json.JSONEncoder(ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    for chunk in encoder.iterencode(result.to_dict()):
        digest.update(chunk.encode("utf-8"))
    return digest.hexdigest()


def _hashed_sources() -> tuple[Path, ...]:
    """Every module whose content decides what the analysis produces.

    `ENGINE_VERSION` marks deliberate semantic generations; this digest is what
    makes an *undeclared* change to the matching rules invalidate the cache on
    its own.  `_cache_matches_events` cannot cover the gap — it validates
    commits, paths, tokens and units, never origins, which is the only thing an
    engine edit alters.

    `breakrule.py` is deliberately excluded (final review, item 7): it is pure
    report layer — thresholds applied to stored signals, nothing it computes
    is persisted — so retuning a threshold must stay retunable without forcing
    a full replay and cache eviction.  `descent.py` and `lineage.py` stay: the
    signals and roots they compute ARE what gets stored.
    """
    package = Path(__file__).resolve().parent
    return tuple(
        sorted(
            (
                package.parent / "draftdown.py",
                package / "descent.py",
                package / "engine.py",
                package / "lineage.py",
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
    content_sha256 TEXT NOT NULL DEFAULT '',
    UNIQUE (cache_id, file_index),
    UNIQUE (cache_id, path)
);
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL UNIQUE REFERENCES files(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    commit_sha TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    token_index INTEGER NOT NULL,
    current_path TEXT NOT NULL,
    current_commit TEXT NOT NULL,
    text TEXT NOT NULL,
    norm TEXT NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    line INTEGER NOT NULL,
    bucket TEXT NOT NULL,
    lexical INTEGER NOT NULL,
    origin_agent TEXT NOT NULL,
    origin_commit TEXT NOT NULL,
    origin_path TEXT NOT NULL,
    origin_token INTEGER NOT NULL,
    candidates_json TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, token_index)
);
CREATE TABLE IF NOT EXISTS units (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    unit_index INTEGER NOT NULL,
    start_token INTEGER NOT NULL,
    end_token INTEGER NOT NULL,
    norm_hash TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, kind, unit_index)
);
CREATE TABLE IF NOT EXISTS lineages (
    cache_id INTEGER NOT NULL REFERENCES cache_meta(id) ON DELETE CASCADE,
    lineage_index INTEGER NOT NULL,
    path TEXT NOT NULL,
    sentence_index INTEGER NOT NULL,
    roots_json TEXT NOT NULL,
    frontiers_json TEXT NOT NULL,
    ancestry_json TEXT NOT NULL,
    descendants_json TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (cache_id, lineage_index)
);
"""

_CACHE_TABLES = (
    "lineages",
    "units",
    "tokens",
    "snapshots",
    "files",
    "caveats",
    "commits",
    "cache_integrity",
    "cache_meta",
)


def _expected_schema_columns() -> dict[str, frozenset[str]]:
    """Derive every owned table's expected columns straight from `_SCHEMA`.

    Data-driven rather than a second hand-maintained column list: a column
    added to `_SCHEMA` (for any table, not just `cache_meta`) automatically
    becomes part of what counts as "compatible" on open, with nothing else
    to keep in sync.
    """
    scratch = sqlite3.connect(":memory:")
    try:
        scratch.executescript(_SCHEMA)
        return {
            table: frozenset(
                row[1] for row in scratch.execute(f"PRAGMA table_info({table})")
            )
            for table in _CACHE_TABLES
        }
    finally:
        scratch.close()


_EXPECTED_COLUMNS = _expected_schema_columns()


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
        a stale table in place would make `replace()` fail against columns
        that no longer exist and take the whole report path down with it.
        Every owned table is checked against `_SCHEMA`, not just `cache_meta`
        -- a column added anywhere (e.g. `files.content_sha256`) must evict a
        pre-existing on-disk table exactly like a `cache_meta` change always
        has, or a legacy cache crashes `replace()` on a miss instead of being
        gracefully rebuilt.
        """
        incompatible = False
        for table, expected in _EXPECTED_COLUMNS.items():
            columns = {
                row[1] for row in self.connection.execute(f"PRAGMA table_info({table})")
            }
            if columns and columns != expected:
                incompatible = True
                break
        if not incompatible:
            return
        with self.connection:
            for table in _CACHE_TABLES:
                self.connection.execute(f"DROP TABLE IF EXISTS {table}")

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
            assert cache_id is not None  # non-None after a successful single-row insert
            self.connection.execute(
                """
                INSERT INTO cache_integrity (cache_id, payload_sha256)
                VALUES (?, ?)
                """,
                (cache_id, _payload_digest(result)),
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
                        _compact_json(sorted(item.paths)),
                    )
                    for index, item in enumerate(result.caveats)
                ),
            )
            for file_index, file in enumerate(
                sorted(result.files, key=lambda item: item.path)
            ):
                self._insert_file(cache_id, file_index, file)
            self._insert_lineages(cache_id, result.lineages)

    def _insert_lineages(
        self, cache_id: int, lineages: tuple[SentenceLineage, ...]
    ) -> None:
        """Persist the descent overlay verbatim, in the order it was produced.

        `_replay` already emits lineages sorted by `(path, sentence_index)`, and
        the payload digest covers them, so the row order is the canonical one
        rather than something the loader has to reconstruct.
        """
        self.connection.executemany(
            """
            INSERT INTO lineages (
                cache_id, lineage_index, path, sentence_index,
                roots_json, frontiers_json, ancestry_json, descendants_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                (
                    cache_id,
                    index,
                    lineage.path,
                    lineage.sentence_index,
                    _compact_json(
                        [
                            {
                                "agent": root.agent,
                                "commit": root.commit,
                                "norms": list(root.norms),
                                "path": root.path,
                                "sentence_index": root.sentence_index,
                            }
                            for root in lineage.roots
                        ]
                    ),
                    _compact_json(
                        [
                            [
                                [
                                    signals.survival,
                                    signals.edit_similarity,
                                    signals.vocabulary,
                                ]
                                for signals in frontier
                            ]
                            for frontier in lineage.frontiers
                        ]
                    ),
                    _compact_json(
                        [
                            {
                                "agent": ref.agent,
                                "commit": ref.commit,
                                "norms": list(ref.norms),
                                "path": ref.path,
                            }
                            for ref in lineage.ancestry
                        ]
                    ),
                    _compact_json(
                        [list(indices) for indices in lineage.descendants]
                    ),
                )
                for index, lineage in enumerate(lineages)
            ),
        )

    def _insert_file(self, cache_id: int, file_index: int, file: AnalyzedFile) -> None:
        cursor = self.connection.execute(
            """
            INSERT INTO files (cache_id, file_index, path, commit_sha, content_sha256)
            VALUES (?, ?, ?, ?, ?)
            """,
            (cache_id, file_index, file.path, file.commit, file.content_sha256),
        )
        file_id = cursor.lastrowid
        snapshot = self.connection.execute(
            "INSERT INTO snapshots (file_id, path, commit_sha) VALUES (?, ?, ?)",
            (file_id, file.path, file.commit),
        )
        snapshot_id = snapshot.lastrowid
        self.connection.executemany(
            """
            INSERT INTO tokens (
                snapshot_id, token_index, current_path, current_commit, text, norm,
                start_offset, end_offset, line, bucket, lexical, origin_agent,
                origin_commit, origin_path, origin_token, candidates_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                (
                    snapshot_id,
                    index,
                    file.path,
                    file.commit,
                    token.token.text,
                    token.token.norm,
                    token.token.start,
                    token.token.end,
                    token.token.line,
                    token.token.bucket,
                    int(token.token.lexical),
                    token.origin.agent,
                    token.origin.commit,
                    token.origin.path,
                    token.origin.token_index,
                    _compact_json(
                        [
                            {
                                "agent": candidate.agent,
                                "commit": candidate.commit,
                                "path": candidate.path,
                                "token_index": candidate.token_index,
                            }
                            for candidate in sorted(
                                token.origin.candidates,
                                key=lambda item: (
                                    item.agent,
                                    item.commit,
                                    item.path,
                                    item.token_index,
                                ),
                            )
                        ]
                    ),
                )
                for index, token in enumerate(file.tokens)
            ),
        )
        for kind, units in (
            ("sentence", file.sentences),
            ("paragraph", file.paragraphs),
        ):
            self.connection.executemany(
                """
                INSERT INTO units (
                    snapshot_id, kind, unit_index, start_token, end_token, norm_hash
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    (
                        snapshot_id,
                        kind,
                        index,
                        unit.start_token,
                        unit.end_token,
                        unit.norm_hash,
                    )
                    for index, unit in enumerate(units)
                ),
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
        files = tuple(
            self._load_file(snapshot_id, path, commit, content_sha256)
            for snapshot_id, path, commit, content_sha256 in self.connection.execute(
                """
                SELECT snapshots.id, files.path, files.commit_sha, files.content_sha256
                FROM files JOIN snapshots ON snapshots.file_id = files.id
                WHERE files.cache_id = ?
                ORDER BY files.file_index, files.path
                """,
                (cache_id,),
            )
        )
        result = AnalysisResult(
            ledger_tip, files, commits, caveats, self._load_lineages(cache_id)
        )
        return result if _payload_digest(result) == payload_sha256 else None

    def _load_lineages(self, cache_id: int) -> tuple[SentenceLineage, ...]:
        return tuple(
            SentenceLineage(
                path,
                sentence_index,
                tuple(
                    TaintRoot(
                        root["commit"],
                        root["agent"],
                        root["path"],
                        root["sentence_index"],
                        tuple(root["norms"]),
                    )
                    for root in json.loads(roots_json)
                ),
                tuple(
                    tuple(DescentSignals(*triple) for triple in frontier)
                    for frontier in json.loads(frontiers_json)
                ),
                tuple(
                    AncestorRef(
                        ref["commit"],
                        ref["agent"],
                        ref["path"],
                        tuple(ref["norms"]),
                    )
                    for ref in json.loads(ancestry_json)
                ),
                tuple(
                    tuple(indices) for indices in json.loads(descendants_json)
                ),
            )
            for (
                path,
                sentence_index,
                roots_json,
                frontiers_json,
                ancestry_json,
                descendants_json,
            ) in self.connection.execute(
                """
                SELECT path, sentence_index, roots_json, frontiers_json,
                       ancestry_json, descendants_json
                FROM lineages WHERE cache_id = ? ORDER BY lineage_index
                """,
                (cache_id,),
            )
        )

    def _load_file(
        self, snapshot_id: int, path: str, commit: str, content_sha256: str
    ) -> AnalyzedFile:
        tokens = tuple(
            AttributedToken(
                Token(text, norm, start, end, line, bucket, bool(lexical)),
                OriginRef(
                    origin_agent,
                    origin_commit,
                    origin_path,
                    origin_token,
                    tuple(
                        SourceRef(
                            candidate["agent"],
                            candidate["commit"],
                            candidate["path"],
                            candidate["token_index"],
                        )
                        for candidate in json.loads(candidates_json)
                    ),
                ),
            )
            for (
                text,
                norm,
                start,
                end,
                line,
                bucket,
                lexical,
                origin_agent,
                origin_commit,
                origin_path,
                origin_token,
                candidates_json,
            ) in self.connection.execute(
                """
                SELECT text, norm, start_offset, end_offset, line, bucket, lexical,
                       origin_agent, origin_commit, origin_path, origin_token, candidates_json
                FROM tokens WHERE snapshot_id = ? ORDER BY token_index
                """,
                (snapshot_id,),
            )
        )
        sentences = self._load_units(snapshot_id, "sentence")
        paragraphs = self._load_units(snapshot_id, "paragraph")
        return AnalyzedFile(path, commit, tokens, sentences, paragraphs, content_sha256)

    def _load_units(self, snapshot_id: int, kind: str) -> tuple[Unit, ...]:
        return tuple(
            Unit(kind, start_token, end_token, norm_hash)
            for start_token, end_token, norm_hash in self.connection.execute(
                """
                SELECT start_token, end_token, norm_hash FROM units
                WHERE snapshot_id = ? AND kind = ? ORDER BY unit_index
                """,
                (snapshot_id, kind),
            )
        )

    def clear(self) -> None:
        """Remove all derived cache rows without touching the vault or ledger."""
        with self.connection:
            self.connection.execute("DELETE FROM cache_meta")


def _key_values(key: CacheKey) -> tuple[str, str, str, str]:
    return key.ledger_tip, key.engine_version, key.source_hash, key.config_hash
