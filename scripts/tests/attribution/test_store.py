import hashlib
import json
import sqlite3
from dataclasses import replace
from threading import Event, Thread

import pytest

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
from attribution import store as store_module
from attribution.store import CacheKey, GraphStore, build_cache_key
from attribution.tokenizer import tokenize


def sample_result() -> AnalysisResult:
    unknown = AttributedToken(
        Token("Unknown", "unknown", 0, 7, 1, "body", True),
        OriginRef("unknown", "base", "drafts/original.md", 0),
    )
    claude = AttributedToken(
        Token("Claude", "claude", 8, 14, 1, "draftnote", True),
        OriginRef(
            "claude",
            "c1",
            "drafts/current.md",
            1,
            (SourceRef("unknown", "base", "drafts/original.md", 0),),
        ),
    )
    human = AttributedToken(
        Token("Human", "human", 15, 20, 2, "body", True),
        OriginRef(
            "human",
            "c2",
            "drafts/current.md",
            2,
            (
                SourceRef("claude", "c1", "drafts/current.md", 1),
                SourceRef("unknown", "base", "drafts/original.md", 0),
            ),
        ),
    )
    return AnalysisResult(
        ledger_tip="c2",
        files=(
            AnalyzedFile(
                path="drafts/current.md",
                commit="c2",
                tokens=(unknown, claude, human),
                sentences=(Unit("sentence", 0, 3, "sentence-hash"),),
                paragraphs=(Unit("paragraph", 0, 3, "paragraph-hash"),),
                content_sha256="hash",
            ),
        ),
        commits=(
            CommitInfo("base", "2026-08-17T09:00:00Z", "unknown", "baseline"),
            CommitInfo("c1", "2026-08-17T09:01:00Z", "claude", "hook"),
            CommitInfo("c2", "2026-08-17T09:02:00Z", "human", "catchup"),
        ),
        caveats=(
            CaptureCaveat("c2", "catchup", "human", ("drafts/a.md", "drafts/z.md")),
        ),
    )


def key() -> CacheKey:
    return CacheKey("c2", "origin-v1", "tokenizer-digest", "config-digest")


def test_store_round_trips_canonical_result_after_reopen(tmp_path):
    path = tmp_path / "graph.sqlite"
    result = sample_result()
    with GraphStore(path) as store:
        store.replace(key(), result)

    with GraphStore(path) as store:
        loaded = store.load(key())

    assert loaded is not None
    assert loaded.to_json() == result.to_json()
    with sqlite3.connect(path) as connection:
        names = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        content, file_json = connection.execute(
            "SELECT content, file_json FROM snapshots"
        ).fetchone()
        run_count = connection.execute(
            "SELECT COUNT(*) FROM origin_runs"
        ).fetchone()[0]
        integrity = (
            connection.execute("SELECT payload_sha256 FROM cache_integrity").fetchone()
            if "cache_integrity" in names
            else None
        )
    assert {
        "cache_meta",
        "cache_integrity",
        "commits",
        "caveats",
        "files",
        "snapshots",
        "origin_runs",
        "candidates",
    } <= names
    assert names.isdisjoint({"tokens", "units"})
    # The synthetic fixture cannot come out of `tokenize`, so it must be
    # stored verbatim rather than as content + origin runs.
    assert content is None
    assert file_json is not None
    assert run_count == 0
    prepared = tuple(store_module._prepare_file(file) for file in result.files)
    lineages = tuple(store_module._prepare_lineage(item) for item in result.lineages)
    assert integrity == (
        store_module._stored_digest(
            result.ledger_tip, result.commits, result.caveats, prepared, lineages
        ),
    )


@pytest.mark.parametrize(
    "mutation",
    ("DELETE FROM cache_integrity", "UPDATE cache_integrity SET payload_sha256 = '0'"),
)
def test_store_misses_when_integrity_record_is_missing_or_tampered(
    tmp_path,
    mutation,
):
    path = tmp_path / "graph.sqlite"
    with GraphStore(path) as store:
        store.replace(key(), sample_result())
        integrity_exists = store.connection.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type = 'table' AND name = 'cache_integrity'
            """
        ).fetchone()
        if integrity_exists is not None:
            store.connection.execute(mutation)
        loaded = store.load(key())

    assert loaded is None


def test_store_misses_when_cached_payload_rows_are_tampered(tmp_path):
    path = tmp_path / "graph.sqlite"
    with GraphStore(path) as store:
        store.replace(key(), sample_result())
        store.connection.execute(
            "UPDATE snapshots SET file_json = replace(file_json, 'Human', 'Tampered')"
        )
        assert store.connection.in_transaction
        loaded = store.load(key())
        transaction_still_owned_by_caller = store.connection.in_transaction

    assert loaded is None
    assert transaction_still_owned_by_caller


def test_opening_legacy_cache_schema_adds_integrity_and_misses_old_payload(tmp_path):
    path = tmp_path / "graph.sqlite"
    result = sample_result()
    with GraphStore(path) as store:
        store.replace(key(), result)
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE IF EXISTS cache_integrity")

    with GraphStore(path) as store:
        names = {
            row[0]
            for row in store.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        legacy_loaded = store.load(key())
        store.replace(key(), result)
        rebuilt_loaded = store.load(key())

    assert "cache_integrity" in names
    assert legacy_loaded is None
    assert rebuilt_loaded is not None
    assert rebuilt_loaded.to_json() == result.to_json()


def test_store_requires_an_exact_cache_key(tmp_path):
    path = tmp_path / "graph.sqlite"
    base = key()
    with GraphStore(path) as store:
        store.replace(base, sample_result())
        for changed in (
            replace(base, ledger_tip="other-tip"),
            replace(base, engine_version="origin-v2"),
            replace(base, source_hash="other-source"),
            replace(base, config_hash="other-config"),
        ):
            assert store.load(changed) is None


def test_load_uses_one_snapshot_during_concurrent_replacement(tmp_path):
    path = tmp_path / "graph.sqlite"
    old_key = key()
    new_key = replace(old_key, config_hash="other-config")
    old_result = sample_result()
    new_result = replace(old_result, caveats=())
    before_integrity = Event()
    resume_reader = Event()
    reader_timed_out = Event()
    loaded: list[AnalysisResult | None] = []
    reader_errors: list[Exception] = []

    def read_while_replacing() -> None:
        try:
            with GraphStore(path) as reader:

                def pause_after_metadata(statement: str) -> None:
                    if "SELECT payload_sha256 FROM cache_integrity" in statement:
                        before_integrity.set()
                        if not resume_reader.wait(timeout=5):
                            reader_timed_out.set()

                reader.connection.set_trace_callback(pause_after_metadata)
                loaded.append(reader.load(old_key))
        except Exception as error:
            reader_errors.append(error)

    with GraphStore(path) as writer:
        journal_mode = writer.connection.execute(
            "PRAGMA journal_mode = WAL"
        ).fetchone()[0]
        writer.replace(old_key, old_result)
        old_cache_id = writer.connection.execute(
            "SELECT id FROM cache_meta"
        ).fetchone()[0]
        reader_thread = Thread(target=read_while_replacing)
        reader_thread.start()
        try:
            assert before_integrity.wait(timeout=5)
            writer.replace(new_key, new_result)
            new_cache_id = writer.connection.execute(
                "SELECT id FROM cache_meta"
            ).fetchone()[0]
        finally:
            resume_reader.set()
        reader_thread.join(timeout=5)

        old_after_replace = writer.load(old_key)
        new_after_replace = writer.load(new_key)

    assert journal_mode == "wal"
    assert old_cache_id == new_cache_id == 1
    assert not reader_thread.is_alive()
    assert not reader_timed_out.is_set()
    assert reader_errors == []
    assert loaded == [old_result]
    assert old_after_replace is None
    assert new_after_replace == new_result


def test_current_engine_key_rejects_and_replaces_same_input_origin_v1_cache(
    tmp_vault,
):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    current_key = build_cache_key(cfg, ledger)
    preview_key = replace(current_key, engine_version="origin-v1")
    preview_result = AnalysisResult(current_key.ledger_tip, (), (), ())
    current_result = replace(sample_result(), ledger_tip=current_key.ledger_tip)
    path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"

    with GraphStore(path) as store:
        store.replace(preview_key, preview_result)
        stale_hit = store.load(current_key)
        store.replace(current_key, current_result)
        preview_after_replace = store.load(preview_key)
        current_after_replace = store.load(current_key)
        meta_count = store.connection.execute(
            "SELECT COUNT(*) FROM cache_meta"
        ).fetchone()[0]

    assert stale_hit is None
    assert current_key.engine_version == store_module.ENGINE_VERSION
    assert preview_after_replace is None
    assert current_after_replace is not None
    assert current_after_replace.to_json() == current_result.to_json()
    assert meta_count == 1


def test_replacing_a_different_key_keeps_only_one_complete_graph(tmp_path):
    path = tmp_path / "graph.sqlite"
    old_key = key()
    new_key = replace(old_key, ledger_tip="c3")
    new_result = replace(sample_result(), ledger_tip="c3")

    with GraphStore(path) as store:
        store.replace(old_key, sample_result())
        store.replace(new_key, new_result)

        table_names = {
            row[0]
            for row in store.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        row_counts = {
            table: (
                store.connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if table in table_names
                else 0
            )
            for table in (
                "cache_meta",
                "cache_integrity",
                "commits",
                "caveats",
                "files",
                "snapshots",
                "origin_runs",
                "candidates",
            )
        }
        old_loaded = store.load(old_key)
        new_loaded = store.load(new_key)

    assert row_counts == {
        "cache_meta": 1,
        "cache_integrity": 1,
        "commits": 3,
        "caveats": 1,
        "files": 1,
        "snapshots": 1,
        "origin_runs": 0,
        "candidates": 0,
    }
    assert old_loaded is None
    assert new_loaded is not None
    assert new_loaded.to_json() == new_result.to_json()


def test_clear_removes_only_cached_rows(tmp_vault):
    path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"
    ledger = Ledger(tmp_vault)
    ledger.init()
    config = tmp_vault / ".attribution" / "config.toml"
    config_before = config.read_bytes()
    ledger_head = ledger.git_dir / "HEAD"
    ledger_before = ledger_head.read_bytes()
    with GraphStore(path) as store:
        store.replace(key(), sample_result())
        store.clear()
        assert store.load(key()) is None

    assert config.read_bytes() == config_before
    assert ledger_head.read_bytes() == ledger_before


def test_cache_key_covers_engine_code_ledger_and_analysis_configuration(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    original = build_cache_key(cfg, ledger)

    assert original.engine_version == store_module.ENGINE_VERSION
    assert original.ledger_tip == ledger.tip()[0]
    assert original == build_cache_key(cfg, ledger)
    for changed in (
        replace(cfg, scope=("other/**/*.md",)),
        replace(cfg, exclude=("drafts/private/**",)),
        replace(cfg, include_ignored=not cfg.include_ignored),
        replace(cfg, agents={**cfg.agents, "human": "Other <other@test>"}),
        replace(cfg, matching={"copy_min_tokens": 99}),
    ):
        assert build_cache_key(changed, ledger).config_hash != original.config_hash


def test_the_declared_engine_generation_is_the_one_the_spec_names():
    """`ENGINE_VERSION` is a declaration, so something must hold it to a value.

    Correctness does not depend on it: `_source_hash` digests `engine.py` and
    `span_match.py`, so a change to the matching rules invalidates every
    cached graph whether or not anyone remembers to bump the version. What the
    version carries is the *statement* that the generation changed -- spec
    §5.3 cites `origin-v4` -> `origin-v5` as the declaration that apparatus
    became transparent to the copy channel, and a cache built under the old
    rule is not to be mixed with results built under the new one. Every other
    assertion in this file compares the key's version against the constant, so
    the pair could drift together and stay green. This one names the value.

    Changing it is not forbidden -- a later semantic generation should -- but
    it must be a deliberate edit that updates §5.3 alongside, not a revert.
    """
    assert store_module.ENGINE_VERSION == "origin-v5"


def test_source_hash_covers_every_module_that_decides_attribution():
    """A semantic engine edit must invalidate the cache without a manual bump.

    `breakrule.py` is deliberately absent (final review, item 7): it is pure
    report layer -- nothing it computes is stored -- so retuning a threshold
    must not force a rebuild.  `descent.py` and `lineage.py` stay, since their
    outputs ARE stored.
    """
    paths = store_module._hashed_sources()

    assert {path.name for path in paths if path.parent.name == "attribution"} == {
        "descent.py",
        "engine.py",
        "lineage.py",
        "models.py",
        "span_match.py",
        "tokenizer.py",
    }

    # DraftDown's prose classification decides bucket assignment, so its
    # sources are hashed too.  It is a package rather than a flat module now,
    # so this asserts coverage of the package rather than one filename.
    assert [path for path in paths if path.parent.name == "draftdown"]


def test_source_hash_changes_when_any_hashed_source_changes(tmp_path, monkeypatch):
    first = tmp_path / "a.py"
    second = tmp_path / "b.py"
    first.write_text("one\n")
    second.write_text("two\n")
    monkeypatch.setattr(store_module, "_hashed_sources", lambda: (first, second))
    original = store_module._source_hash()

    second.write_text("two changed\n")

    assert store_module._source_hash() != original
    assert store_module._source_hash() == store_module._source_hash()


@pytest.mark.parametrize(
    "legacy_columns",
    (
        # The pre-release preview schema, before the frozen result tip.
        "id INTEGER PRIMARY KEY, ledger_tip TEXT, engine_version TEXT,"
        " tokenizer_hash TEXT, config_hash TEXT",
        # The live origin-v1 schema, keyed on the tokenizer-only digest.
        "id INTEGER PRIMARY KEY, ledger_tip TEXT, engine_version TEXT,"
        " tokenizer_hash TEXT, config_hash TEXT, result_ledger_tip TEXT",
    ),
)
def test_store_evicts_a_cache_written_under_an_incompatible_schema(
    tmp_path, legacy_columns
):
    """A legacy graph must miss and be replaced, never crash the report path."""
    path = tmp_path / "graph.sqlite"
    with sqlite3.connect(path) as connection:
        connection.execute(f"CREATE TABLE cache_meta ({legacy_columns})")
        connection.execute(
            "INSERT INTO cache_meta (ledger_tip, engine_version, tokenizer_hash,"
            " config_hash) VALUES ('c2', 'origin-v1', 'stale', 'config-digest')"
        )

    result = sample_result()
    with GraphStore(path) as store_under_test:
        assert store_under_test.load(key()) is None
        store_under_test.replace(key(), result)
        loaded = store_under_test.load(key())

    assert loaded is not None
    assert loaded.to_json() == result.to_json()


def test_content_hash_round_trips(tmp_path):
    """The stored graph carries each file's content hash verbatim."""
    content = "alpha beta gamma\n"
    result = replace(
        sample_result(),
        files=(
            replace(
                sample_result().files[0],
                content_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            ),
        ),
    )
    store_path = tmp_path / "graph.sqlite"
    with GraphStore(store_path) as store:
        store.replace(key(), result)
    with GraphStore(store_path) as store:
        loaded = store.load(key())

    assert loaded is not None
    assert loaded.files[0].content_sha256 == result.files[0].content_sha256
    assert len(loaded.files[0].content_sha256) == 64


def test_store_round_trips_sentence_lineages(tmp_path):
    """The payload digest covers lineages, so a loader that silently drops them
    turns every cache hit on an agent-touched vault into a miss."""
    path = tmp_path / "graph.sqlite"
    result = replace(
        sample_result(),
        lineages=(
            SentenceLineage(
                path="drafts/current.md",
                sentence_index=0,
                roots=(
                    TaintRoot("c1", "claude", "drafts/current.md", 0, ("origin",)),
                    TaintRoot("c2", "codex", "drafts/other.md", 3, ("graph", "node")),
                ),
                frontiers=(
                    (DescentSignals(1 / 12, 0.25, 0.75),),
                    (DescentSignals(1.0, 0.0, 0.125), DescentSignals(0.0, 1.0, 0.5)),
                ),
                ancestry=(
                    AncestorRef("c0", "claude", "drafts/original.md", ("prose",)),
                ),
                descendants=(
                    (4, 2),
                    (5, 3, 1),
                ),
            ),
        ),
    )
    with GraphStore(path) as store:
        store.replace(key(), result)

    with GraphStore(path) as store:
        loaded = store.load(key())

    assert loaded is not None
    assert loaded == result
    assert loaded.to_json() == result.to_json()


def test_store_round_trips_descendants(tmp_path):
    """Store and load an AnalysisResult with non-empty, multi-element descendants.

    Must catch truncation, reordering, and dropping of the descendants encoding.
    Includes two roots with different descendant sets to test both tuple structure
    and individual element integrity.
    """
    path = tmp_path / "graph.sqlite"
    result = replace(
        sample_result(),
        lineages=(
            SentenceLineage(
                path="drafts/current.md",
                sentence_index=0,
                roots=(
                    TaintRoot("c1", "claude", "drafts/current.md", 0, ("origin",)),
                    TaintRoot("c2", "codex", "drafts/other.md", 3, ("graph", "node")),
                ),
                frontiers=(
                    (DescentSignals(1 / 12, 0.25, 0.75),),
                    (DescentSignals(1.0, 0.0, 0.125), DescentSignals(0.0, 1.0, 0.5)),
                ),
                ancestry=(
                    AncestorRef("c0", "claude", "drafts/original.md", ("prose",)),
                ),
                descendants=(
                    (5, 2, 1),  # descendants from root 1 (non-ascending to catch sort regressions)
                    (3, 0),      # descendants from root 2 (non-ascending to catch sort regressions)
                ),
            ),
        ),
    )
    with GraphStore(path) as store:
        store.replace(key(), result)

    with GraphStore(path) as store:
        loaded = store.load(key())

    assert loaded is not None
    assert loaded.lineages[0].descendants == ((5, 2, 1), (3, 0))
    assert loaded == result
    assert loaded.to_json() == result.to_json()


REAL_CONTENT = (
    "# Retention notes\n"
    "\n"
    "Stiegler reads [[Bernard Stiegler]] on tertiary retention, e.g. the\n"
    "grammatization of memory. The claim survives a second reading.\n"
    "\n"
    "A later paragraph continues the argument with more care and one\n"
    "marker.[^tt1]\n"
    "\n"
    "```draftnote\n"
    "check the Husserl lecture before quoting this\n"
    "```\n"
)
OTHER_CONTENT = (
    "Alpha beta gamma delta. Epsilon zeta eta theta.\n"
    "\n"
    "Iota kappa lambda mu nu.\n"
)


def realistic_result() -> AnalysisResult:
    """Files whose tokens, units and buckets really come from `tokenize`.

    Exercises the compact storage path: several distinct origins per file,
    a lockstep break inside one agent's tokens, sparse (and deliberately
    unsorted) conflict candidates, and an empty file.
    """
    document = tokenize(REAL_CONTENT)
    assert len(document.tokens) >= 20

    def origin(index: int) -> OriginRef:
        if index < 5:
            return OriginRef("unknown", "base", "drafts/real.md", index)
        if index < 10:
            candidates = ()
            if index == 6:
                candidates = (
                    SourceRef("unknown", "base", "drafts/z.md", 9),
                    SourceRef("claude", "c1", "drafts/a.md", 2),
                )
            return OriginRef("claude", "c1", "drafts/donor.md", index + 95, candidates)
        if index == 10:
            # Same source, but the origin index breaks lockstep: its own run.
            return OriginRef("claude", "c1", "drafts/donor.md", 7)
        candidates = (
            (SourceRef("human", "c2", "drafts/real.md", 3),) if index == 12 else ()
        )
        return OriginRef("human", "c2", "drafts/real.md", index, candidates)

    real = AnalyzedFile(
        "drafts/real.md",
        "c2",
        tuple(
            AttributedToken(token, origin(index))
            for index, token in enumerate(document.tokens)
        ),
        document.sentences,
        document.paragraphs,
        hashlib.sha256(REAL_CONTENT.encode("utf-8")).hexdigest(),
    )
    other_document = tokenize(OTHER_CONTENT)
    sources = (("unknown", "base"), ("claude", "c1"), ("human", "c2"))
    other = AnalyzedFile(
        "drafts/other.md",
        "c1",
        tuple(
            AttributedToken(
                token,
                OriginRef(*sources[(index // 3) % 3], "drafts/other.md", index),
            )
            for index, token in enumerate(other_document.tokens)
        ),
        other_document.sentences,
        other_document.paragraphs,
        hashlib.sha256(OTHER_CONTENT.encode("utf-8")).hexdigest(),
    )
    empty = AnalyzedFile(
        "drafts/empty.md", "c0", (), (), (),
        hashlib.sha256(b"").hexdigest(),
    )
    return AnalysisResult(
        ledger_tip="c9",
        files=(empty, other, real),
        commits=(
            CommitInfo("base", "2026-08-17T09:00:00Z", "unknown", "baseline"),
            CommitInfo("c1", "2026-08-17T09:01:00Z", "claude", "hook"),
            CommitInfo("c2", "2026-08-17T09:02:00Z", "human", "catchup"),
        ),
        caveats=(
            CaptureCaveat("c2", "catchup", "human", ("drafts/z.md", "drafts/a.md")),
        ),
    )


def test_store_round_trips_tokenizer_true_files_as_content_and_runs(tmp_path):
    path = tmp_path / "graph.sqlite"
    result = realistic_result()
    with GraphStore(path) as store:
        store.replace(key(), result)

    with GraphStore(path) as store:
        loaded = store.load(key())

    assert loaded == result
    assert loaded.to_json() == result.to_json()
    with sqlite3.connect(path) as connection:
        snapshots = {
            row[0]: (row[1], row[2], row[3])
            for row in connection.execute(
                """
                SELECT snapshots.path, snapshots.content, snapshots.file_json,
                       (SELECT COUNT(*) FROM origin_runs
                        WHERE origin_runs.snapshot_id = snapshots.id)
                FROM snapshots
                """
            )
        }
        candidate_count = connection.execute(
            "SELECT COUNT(*) FROM candidates"
        ).fetchone()[0]
    # Every file took the compact path: content + runs, no verbatim fallback.
    assert all(file_json is None for _, file_json, _ in snapshots.values())
    # The renderer cannot know about text after the final token, so the
    # trailing newline is the one permitted (tokenization-invisible) loss.
    assert snapshots["drafts/real.md"][0] == REAL_CONTENT.rstrip("\n")
    assert snapshots["drafts/other.md"][0] == OTHER_CONTENT.rstrip("\n")
    assert snapshots["drafts/empty.md"][0] == ""
    assert snapshots["drafts/real.md"][2] == 4
    assert snapshots["drafts/empty.md"][2] == 0
    expected_other_runs = len(
        store_module._origin_runs(
            next(file for file in result.files if file.path == "drafts/other.md").tokens
        )
    )
    assert snapshots["drafts/other.md"][2] == expected_other_runs > 1
    assert candidate_count == 3


@pytest.mark.parametrize(
    "mutation",
    (
        "UPDATE snapshots SET content = content || ' ' WHERE path = 'drafts/real.md'",
        "UPDATE origin_runs SET origin_start = origin_start + 1 WHERE run_index = 0",
        "UPDATE origin_runs SET agent = 'human' WHERE agent = 'claude'",
        "DELETE FROM candidates",
        "UPDATE candidates SET origin_token = origin_token + 7",
        "UPDATE commits SET agent = 'claude' WHERE commit_index = 0",
        "UPDATE caveats SET paths_json = '[]'",
        "UPDATE cache_meta SET result_ledger_tip = 'forged'",
    ),
)
def test_store_misses_when_any_stored_row_is_tampered(tmp_path, mutation):
    path = tmp_path / "graph.sqlite"
    with GraphStore(path) as store:
        store.replace(key(), realistic_result())
        store.connection.execute(mutation)
        assert store.load(key()) is None


def test_store_misses_when_runs_do_not_tile_even_if_digest_matches(tmp_path):
    """Structural validation must hold even against a recomputed digest."""
    path = tmp_path / "graph.sqlite"
    with GraphStore(path) as store:
        store.replace(key(), realistic_result())
        store.connection.execute(
            "UPDATE origin_runs SET token_count = token_count + 1 WHERE run_index = 0"
        )
        cache_id, tip = store.connection.execute(
            "SELECT id, result_ledger_tip FROM cache_meta"
        ).fetchone()
        commits = tuple(
            CommitInfo(*row)
            for row in store.connection.execute(
                """
                SELECT commit_sha, authored_at, agent, capture FROM commits
                WHERE cache_id = ? ORDER BY commit_index
                """,
                (cache_id,),
            )
        )
        caveats = tuple(
            CaptureCaveat(commit, capture, agent, tuple(json.loads(paths_json)))
            for commit, capture, agent, paths_json in store.connection.execute(
                """
                SELECT commit_sha, capture, agent, paths_json FROM caveats
                WHERE cache_id = ? ORDER BY caveat_index
                """,
                (cache_id,),
            )
        )
        stored = tuple(
            store._load_prepared(
                snapshot_id, file_path, commit, content_sha256, content, file_json
            )
            for snapshot_id, file_path, commit, content_sha256, content, file_json in (
                store.connection.execute(
                    """
                    SELECT snapshots.id, files.path, files.commit_sha,
                           files.content_sha256, snapshots.content,
                           snapshots.file_json
                    FROM files JOIN snapshots ON snapshots.file_id = files.id
                    WHERE files.cache_id = ? ORDER BY files.file_index
                    """,
                    (cache_id,),
                )
            )
        )
        lineages = store._load_prepared_lineages(cache_id)
        store.connection.execute(
            "UPDATE cache_integrity SET payload_sha256 = ?",
            (store_module._stored_digest(tip, commits, caveats, stored, lineages),),
        )

        assert store.load(key()) is None


def test_store_evicts_the_per_token_generation_cache(tmp_path):
    """The 300 MB per-token schema kept `cache_meta` identical, so eviction
    must key off the payload tables, not the metadata columns."""
    path = tmp_path / "graph.sqlite"
    base = key()
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE cache_meta (
                id INTEGER PRIMARY KEY, ledger_tip TEXT NOT NULL,
                engine_version TEXT NOT NULL, source_hash TEXT NOT NULL,
                config_hash TEXT NOT NULL, result_ledger_tip TEXT NOT NULL,
                UNIQUE (ledger_tip, engine_version, source_hash, config_hash));
            CREATE TABLE cache_integrity (
                cache_id INTEGER PRIMARY KEY, payload_sha256 TEXT NOT NULL);
            CREATE TABLE commits (
                cache_id INTEGER NOT NULL, commit_index INTEGER NOT NULL,
                commit_sha TEXT NOT NULL, authored_at TEXT NOT NULL,
                agent TEXT NOT NULL, capture TEXT NOT NULL,
                PRIMARY KEY (cache_id, commit_index));
            CREATE TABLE caveats (
                cache_id INTEGER NOT NULL, caveat_index INTEGER NOT NULL,
                commit_sha TEXT NOT NULL, capture TEXT NOT NULL,
                agent TEXT NOT NULL, paths_json TEXT NOT NULL,
                PRIMARY KEY (cache_id, caveat_index));
            CREATE TABLE files (
                id INTEGER PRIMARY KEY, cache_id INTEGER NOT NULL,
                file_index INTEGER NOT NULL, path TEXT NOT NULL,
                commit_sha TEXT NOT NULL);
            CREATE TABLE snapshots (
                id INTEGER PRIMARY KEY, file_id INTEGER NOT NULL UNIQUE,
                path TEXT NOT NULL, commit_sha TEXT NOT NULL);
            CREATE TABLE tokens (
                snapshot_id INTEGER NOT NULL, token_index INTEGER NOT NULL,
                current_path TEXT NOT NULL, current_commit TEXT NOT NULL,
                text TEXT NOT NULL, norm TEXT NOT NULL,
                start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL,
                line INTEGER NOT NULL, bucket TEXT NOT NULL,
                lexical INTEGER NOT NULL, origin_agent TEXT NOT NULL,
                origin_commit TEXT NOT NULL, origin_path TEXT NOT NULL,
                origin_token INTEGER NOT NULL, candidates_json TEXT NOT NULL,
                PRIMARY KEY (snapshot_id, token_index));
            CREATE TABLE units (
                snapshot_id INTEGER NOT NULL, kind TEXT NOT NULL,
                unit_index INTEGER NOT NULL, start_token INTEGER NOT NULL,
                end_token INTEGER NOT NULL, norm_hash TEXT NOT NULL,
                PRIMARY KEY (snapshot_id, kind, unit_index));
            """
        )
        connection.execute(
            """
            INSERT INTO cache_meta
                (ledger_tip, engine_version, source_hash, config_hash, result_ledger_tip)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                base.ledger_tip,
                base.engine_version,
                base.source_hash,
                base.config_hash,
                base.ledger_tip,
            ),
        )

    result = sample_result()
    with GraphStore(path) as store:
        assert store.load(base) is None
        store.replace(base, result)
        loaded = store.load(base)
        names = {
            row[0]
            for row in store.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert loaded == result
    assert names.isdisjoint({"tokens", "units"})


def lineage_result() -> AnalysisResult:
    """`sample_result()` plus one fully populated descent-overlay row."""
    return replace(
        sample_result(),
        lineages=(
            SentenceLineage(
                path="drafts/current.md",
                sentence_index=0,
                roots=(
                    TaintRoot("c1", "claude", "drafts/current.md", 0, ("origin",)),
                    TaintRoot("c2", "codex", "drafts/other.md", 3, ("graph", "node")),
                ),
                frontiers=(
                    (DescentSignals(1 / 12, 0.25, 0.75),),
                    (DescentSignals(1.0, 0.0, 0.125), DescentSignals(0.0, 1.0, 0.5)),
                ),
                ancestry=(
                    AncestorRef("c0", "claude", "drafts/original.md", ("prose",)),
                ),
                descendants=((4, 2), (5, 3, 1)),
            ),
        ),
    )


@pytest.mark.parametrize(
    "mutation",
    (
        "DELETE FROM lineages",
        "UPDATE lineages SET roots_json = '[]'",
        "UPDATE lineages SET frontiers_json = '[]'",
        "UPDATE lineages SET ancestry_json = '[]'",
        "UPDATE lineages SET descendants_json = '[]'",
        "UPDATE lineages SET sentence_index = sentence_index + 1",
        "UPDATE lineages SET path = 'drafts/elsewhere.md'",
    ),
)
def test_store_misses_when_the_descent_overlay_is_tampered(tmp_path, mutation):
    """`lineages` is inside the integrity digest, not beside it.

    The Layer 2 record is what says a sentence's wording still descends from
    machine text.  A truncated or edited `lineages` table that loaded silently
    would understate machine descent -- the under-reporting direction, and the
    one error this system exists to prevent -- so every one of its columns has
    to be able to fail the digest.
    """
    path = tmp_path / "graph.sqlite"
    with GraphStore(path) as store:
        store.replace(key(), lineage_result())
        assert store.load(key()) is not None
        store.connection.execute(mutation)
        assert store.load(key()) is None


def test_stored_digest_requires_its_lineage_argument():
    """No default: a new call site must decide about the overlay, not omit it.

    A `lineages=()` default would make "forgot to pass the descent rows" and
    "there are no descent rows" indistinguishable at the call site, and the
    first of those silently drops Layer 2 out of the integrity check.
    """
    result = lineage_result()
    prepared = tuple(store_module._prepare_file(file) for file in result.files)
    with pytest.raises(TypeError):
        store_module._stored_digest(
            result.ledger_tip, result.commits, result.caveats, prepared
        )
    with_rows = store_module._stored_digest(
        result.ledger_tip,
        result.commits,
        result.caveats,
        prepared,
        tuple(store_module._prepare_lineage(item) for item in result.lineages),
    )
    without_rows = store_module._stored_digest(
        result.ledger_tip, result.commits, result.caveats, prepared, ()
    )
    assert with_rows != without_rows


def test_stored_digest_covers_the_file_content_hash(tmp_path):
    """`files.content_sha256` is the second path by which the cache names a
    file's bytes, and it is what `engine._cache_matches_events` compares -- so
    it has to be inside the digest rather than beside it."""
    path = tmp_path / "graph.sqlite"
    with GraphStore(path) as store:
        store.replace(key(), realistic_result())
        assert store.load(key()) is not None
        store.connection.execute(
            "UPDATE files SET content_sha256 = ? WHERE path = 'drafts/real.md'",
            (hashlib.sha256(b"not this file").hexdigest(),),
        )
        assert store.load(key()) is None
