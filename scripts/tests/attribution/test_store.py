import hashlib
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


def _result_with_one_file(tmp_path, content: str) -> AnalysisResult:
    """A minimal one-file result whose file carries `content`'s real digest,
    mirroring `test_content_hash_round_trips` below."""
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    base = sample_result()
    return replace(base, files=(replace(base.files[0], content_sha256=digest),))


def test_payload_digest_matches_json_digest_without_materializing(tmp_path):
    """The incremental digest agrees with the old whole-JSON digest, and never
    builds the payload string."""
    result = _result_with_one_file(tmp_path, content="alpha beta gamma\n")
    expected = hashlib.sha256(result.to_json().encode("utf-8")).hexdigest()

    calls = []
    original = type(result).to_json
    try:
        type(result).to_json = lambda self: (calls.append(1), original(self))[1]
        actual = store_module._payload_digest(result)
    finally:
        type(result).to_json = original

    assert actual == expected
    assert calls == []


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
        candidates = connection.execute(
            "SELECT candidates_json FROM tokens WHERE token_index = 2"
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
        "tokens",
        "units",
    } <= names
    assert candidates == (
        '[{"agent":"claude","commit":"c1","path":"drafts/current.md",'
        '"token_index":1},{"agent":"unknown","commit":"base",'
        '"path":"drafts/original.md","token_index":0}]'
    )
    assert integrity == (hashlib.sha256(result.to_json().encode("utf-8")).hexdigest(),)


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
            "UPDATE tokens SET text = 'Tampered' WHERE token_index = 2"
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
                "tokens",
                "units",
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
        "tokens": 3,
        "units": 2,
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


def test_source_hash_covers_every_module_that_decides_attribution():
    """A semantic engine edit must invalidate the cache without a manual bump.

    `breakrule.py` is deliberately absent (final review, item 7): it is pure
    report layer -- nothing it computes is stored -- so retuning a threshold
    must not force a rebuild.  `descent.py` and `lineage.py` stay, since their
    outputs ARE stored.
    """
    assert {path.name for path in store_module._hashed_sources()} == {
        "draftdown.py",
        "descent.py",
        "engine.py",
        "lineage.py",
        "models.py",
        "span_match.py",
        "tokenizer.py",
    }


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
