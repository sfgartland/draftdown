import sqlite3
from dataclasses import replace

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
    Unit,
)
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
        candidates = connection.execute(
            "SELECT candidates_json FROM tokens WHERE token_index = 2"
        ).fetchone()[0]
    assert {
        "cache_meta",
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


def test_store_requires_an_exact_cache_key(tmp_path):
    path = tmp_path / "graph.sqlite"
    base = key()
    with GraphStore(path) as store:
        store.replace(base, sample_result())
        for changed in (
            replace(base, ledger_tip="other-tip"),
            replace(base, engine_version="origin-v2"),
            replace(base, tokenizer_hash="other-tokenizer"),
            replace(base, config_hash="other-config"),
        ):
            assert store.load(changed) is None


def test_replacing_a_different_key_keeps_only_one_complete_graph(tmp_path):
    path = tmp_path / "graph.sqlite"
    old_key = key()
    new_key = replace(old_key, ledger_tip="c3")
    new_result = replace(sample_result(), ledger_tip="c3")

    with GraphStore(path) as store:
        store.replace(old_key, sample_result())
        store.replace(new_key, new_result)

        row_counts = {
            table: store.connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[
                0
            ]
            for table in (
                "cache_meta",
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

    assert original.engine_version == "origin-v2"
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
