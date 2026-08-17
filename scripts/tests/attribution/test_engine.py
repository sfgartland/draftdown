from dataclasses import replace

from attribution.config import Config
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.models import AnalysisResult, CaptureCaveat, SourceRef
from attribution.store import GraphStore, build_cache_key
from attribution.tokenizer import tokenize as real_tokenize


def initialize(tmp_vault, baseline_files=None):
    baseline_files = baseline_files or {}
    for rel_path, content in baseline_files.items():
        path = tmp_vault / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    baseline = ledger.baseline(cfg)
    return cfg, ledger, baseline


def snapshot(cfg, ledger, rel_path, content, agent, capture="hook"):
    path = cfg.vault / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    commit = ledger.snapshot(
        cfg, rel_path, agent, cfg.agents[agent], capture, f"session-{agent}"
    )
    assert commit is not None
    return commit


def commit_paths(cfg, ledger, paths, agent, capture="watcher"):
    ledger._git("add", "-A", "--", *paths)
    message = (
        f"test event\n\nAttribution-Agent: {agent}\nAttribution-Capture: {capture}"
    )
    ledger._git("commit", f"--author={cfg.agents[agent]}", "-m", message)
    return ledger._git("rev-parse", "HEAD").stdout.strip()


def run_engine(cfg, ledger, *, force=False):
    path = cfg.vault / ".attribution" / "cache" / "graph.sqlite"
    with GraphStore(path) as store:
        return OriginEngine(cfg, ledger, store).analyze(force=force)


def analyzed_file(result, path):
    return next(item for item in result.files if item.path == path)


def origins(file):
    return tuple(token.origin for token in file.tokens)


def agents(file):
    return tuple(token.origin.agent for token in file.tokens)


def test_baseline_is_unknown_and_local_insertions_receive_event_agents(tmp_vault):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/a.md": "Alpha gamma."})

    human = snapshot(cfg, ledger, "drafts/a.md", "Alpha beta gamma.", "human")
    claude = snapshot(cfg, ledger, "drafts/a.md", "Alpha beta delta gamma.", "claude")

    result = run_engine(cfg, ledger)
    file = analyzed_file(result, "drafts/a.md")
    assert [token.token.text for token in file.tokens] == [
        "Alpha",
        "beta",
        "delta",
        "gamma",
        ".",
    ]
    assert agents(file) == ("unknown", "human", "claude", "unknown", "unknown")
    assert origins(file)[0].commit == baseline
    assert origins(file)[1].commit == human
    assert origins(file)[2].commit == claude
    assert origins(file)[3].commit == baseline
    assert origins(file)[4].commit == baseline


def test_exact_paragraphs_then_remaining_sentences_precede_local_diff(tmp_vault):
    original = "First sentence. Second sentence."
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(cfg, ledger, "drafts/a.md", original, "claude")
    source = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        "First sentence. Added words. Second sentence.",
        "human",
    )
    changed = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    assert agents(changed) == (
        "claude",
        "claude",
        "claude",
        "human",
        "human",
        "claude",
        "claude",
        "claude",
        "claude",
    )
    assert origins(changed)[:3] == origins(source)[:3]
    assert origins(changed)[6:] == origins(source)[3:]
    assert all(origin.commit == source_commit for origin in origins(source))


def test_reflow_and_intra_file_paragraph_move_preserve_origin_refs(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        "First paragraph has words.\n\nSecond paragraph has others.",
        "claude",
    )
    before = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        "Second paragraph\n  has others.\n\nFirst paragraph\n has words.",
        "human",
    )
    after = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    assert origins(after)[:5] == origins(before)[5:]
    assert origins(after)[5:] == origins(before)[:5]


def test_exact_paragraph_move_does_not_block_local_diff_of_edited_paragraph(
    tmp_vault,
):
    edited_before = "Alpha beta gamma delta."
    exact = (
        "Moved exact paragraph has one two three four five six seven eight nine "
        "ten words."
    )
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        f"{edited_before}\n\n{exact}",
        "claude",
    )
    before = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")

    edit_commit = snapshot(
        cfg,
        ledger,
        "drafts/a.md",
        f"{exact}\n\nAlpha beta inserted gamma delta.",
        "human",
    )
    after = analyzed_file(run_engine(cfg, ledger), "drafts/a.md")
    before_by_text = {token.token.text: token.origin for token in before.tokens}
    after_by_text = {token.token.text: token.origin for token in after.tokens}

    for text in ("Alpha", "beta", "gamma", "delta"):
        assert after_by_text[text] == before_by_text[text]
        assert after_by_text[text].commit == source_commit
    assert after_by_text["inserted"].agent == "human"
    assert after_by_text["inserted"].commit == edit_commit


def test_cross_file_exact_copy_inherits_claude_and_mixed_origin_vectors(tmp_vault):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/mixed.md": "Alpha gamma."})
    claude_commit = snapshot(
        cfg, ledger, "drafts/claude.md", "Entire paragraph came from Claude.", "claude"
    )
    human_commit = snapshot(
        cfg, ledger, "drafts/mixed.md", "Alpha beta gamma.", "human"
    )
    snapshot(
        cfg,
        ledger,
        "drafts/destination.md",
        "Entire paragraph came from Claude.\n\nAlpha beta gamma.",
        "human",
    )

    result = run_engine(cfg, ledger)
    destination = analyzed_file(result, "drafts/destination.md")
    assert agents(destination) == (
        "claude",
        "claude",
        "claude",
        "claude",
        "claude",
        "claude",
        "unknown",
        "human",
        "unknown",
        "unknown",
    )
    assert all(origin.commit == claude_commit for origin in origins(destination)[:6])
    assert origins(destination)[6].commit == baseline
    assert origins(destination)[7].commit == human_commit


def test_same_commit_files_cannot_attribute_one_another(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    text = "The same new paragraph appears in both files."
    for name in ("z.md", "a.md"):
        (tmp_vault / "drafts" / name).write_text(text, encoding="utf-8")
    event = commit_paths(cfg, ledger, ("drafts/z.md", "drafts/a.md"), "human")

    result = run_engine(cfg, ledger)
    a_file = analyzed_file(result, "drafts/a.md")
    z_file = analyzed_file(result, "drafts/z.md")
    assert set(agents(a_file)) == {"human"}
    assert set(agents(z_file)) == {"human"}
    assert {origin.path for origin in origins(a_file)} == {"drafts/a.md"}
    assert {origin.path for origin in origins(z_file)} == {"drafts/z.md"}
    assert {origin.commit for origin in origins(a_file) + origins(z_file)} == {event}


def test_conflicting_prior_exact_vectors_become_unknown_with_sorted_candidates(
    tmp_vault,
):
    cfg, ledger, _ = initialize(tmp_vault)
    human = snapshot(cfg, ledger, "drafts/a.md", "Alpha beta gamma.", "human")
    claude = snapshot(cfg, ledger, "drafts/b.md", "Alpha beta delta.", "claude")

    target = "Alpha beta epsilon."
    for name in ("b.md", "a.md"):
        (tmp_vault / "drafts" / name).write_text(target, encoding="utf-8")
    convergence = commit_paths(cfg, ledger, ("drafts/b.md", "drafts/a.md"), "human")
    destination_commit = snapshot(
        cfg, ledger, "drafts/destination.md", target, "claude"
    )

    destination = analyzed_file(run_engine(cfg, ledger), "drafts/destination.md")
    assert agents(destination) == ("unknown", "unknown", "human", "unknown")
    assert origins(destination)[0].candidates == (
        SourceRef("claude", claude, "drafts/b.md", 0),
        SourceRef("human", human, "drafts/a.md", 0),
    )
    assert origins(destination)[0].commit == destination_commit
    assert origins(destination)[0].path == "drafts/destination.md"
    assert origins(destination)[0].token_index == 0
    assert origins(destination)[2].commit == convergence
    assert origins(destination)[2].path == "drafts/a.md"
    assert not origins(destination)[2].candidates


def test_hash_collision_does_not_count_as_an_exact_match(tmp_vault, monkeypatch):
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/a.md": "Alpha sentence."})
    human = snapshot(cfg, ledger, "drafts/a.md", "Beta sentence.", "human")

    def colliding_tokenize(text):
        document = real_tokenize(text)
        return replace(
            document,
            sentences=tuple(
                replace(unit, norm_hash="collision") for unit in document.sentences
            ),
            paragraphs=tuple(
                replace(unit, norm_hash="collision") for unit in document.paragraphs
            ),
        )

    monkeypatch.setattr("attribution.engine.tokenize", colliding_tokenize)
    file = analyzed_file(run_engine(cfg, ledger, force=True), "drafts/a.md")

    assert agents(file) == ("human", "unknown", "unknown")
    assert origins(file)[0].commit == human
    assert origins(file)[1].commit == baseline


def test_rename_delete_and_reintroduction_preserve_historical_origins(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(
        cfg, ledger, "drafts/source.md", "Persistent paragraph text.", "claude"
    )

    (tmp_vault / "drafts" / "source.md").rename(tmp_vault / "drafts" / "renamed.md")
    renamed_commit = commit_paths(cfg, ledger, ("drafts",), "human", "catchup")
    renamed = analyzed_file(run_engine(cfg, ledger), "drafts/renamed.md")
    assert set(agents(renamed)) == {"claude"}
    assert all(origin.commit == source_commit for origin in origins(renamed))

    snapshot(cfg, ledger, "drafts/renamed.md", None, "human", "watcher")
    deleted = run_engine(cfg, ledger)
    assert not deleted.files

    snapshot(
        cfg,
        ledger,
        "drafts/reintroduced.md",
        "Persistent paragraph text.",
        "human",
    )
    reintroduced = analyzed_file(run_engine(cfg, ledger), "drafts/reintroduced.md")
    assert set(agents(reintroduced)) == {"claude"}
    assert all(origin.commit == source_commit for origin in origins(reintroduced))
    assert renamed_commit in {caveat.commit for caveat in deleted.caveats}


def test_edited_rename_uses_the_previous_path_as_local_diff_source(tmp_vault):
    original = "\n".join(
        (
            "Alpha one.",
            "Second line.",
            "Third line.",
            "Fourth line.",
            "Fifth line.",
            "Sixth line.",
            "Seventh line.",
            "Eighth line.",
            "Ninth line.",
            "Tenth line.",
        )
    )
    cfg, ledger, baseline = initialize(tmp_vault, {"drafts/source.md": original})
    source = tmp_vault / "drafts" / "source.md"
    renamed = tmp_vault / "drafts" / "renamed.md"
    source.rename(renamed)
    renamed.write_text(
        original.replace("Alpha one.", "Alpha beta one."), encoding="utf-8"
    )
    rename_commit = commit_paths(cfg, ledger, ("drafts",), "human", "catchup")

    file = analyzed_file(run_engine(cfg, ledger), "drafts/renamed.md")
    human_tokens = [token for token in file.tokens if token.origin.agent == "human"]
    assert [(token.token.text, token.origin.commit) for token in human_tokens] == [
        ("beta", rename_commit)
    ]
    assert all(
        token.origin.commit == baseline
        for token in file.tokens
        if token.token.text != "beta"
    )


def test_catchup_and_codex_watcher_events_only_add_sorted_caveats(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Alpha seed.", encoding="utf-8")
    (tmp_vault / "drafts" / "z.md").write_text("Zeta seed.", encoding="utf-8")
    catchup = commit_paths(
        cfg, ledger, ("drafts/z.md", "drafts/a.md"), "human", "catchup"
    )
    codex = snapshot(
        cfg, ledger, "drafts/a.md", "Alpha seed codexword.", "codex", "watcher"
    )
    snapshot(cfg, ledger, "drafts/z.md", "Zeta seed humanword.", "human", "watcher")

    result = run_engine(cfg, ledger)
    assert result.caveats == (
        CaptureCaveat(
            catchup,
            "catchup",
            "human",
            ("drafts/a.md", "drafts/z.md"),
        ),
        CaptureCaveat(
            codex,
            "watcher",
            "codex",
            ("drafts/a.md",),
        ),
    )
    a_file = analyzed_file(result, "drafts/a.md")
    z_file = analyzed_file(result, "drafts/z.md")
    assert (
        next(
            token.origin.agent
            for token in a_file.tokens
            if token.token.text == "codexword"
        )
        == "codex"
    )
    assert (
        next(
            token.origin.agent
            for token in z_file.tokens
            if token.token.text == "humanword"
        )
        == "human"
    )


def test_cache_reuse_force_rebuild_and_clear_are_deterministic(tmp_vault):
    cfg, ledger, _ = initialize(tmp_vault)
    snapshot(cfg, ledger, "drafts/a.md", "Deterministic origin graph.", "claude")
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"

    with GraphStore(cache_path) as store:
        engine = OriginEngine(cfg, ledger, store)
        first = engine.analyze()
        sentinel = AnalysisResult(first.ledger_tip, (), (), ())
        store.replace(build_cache_key(cfg, ledger), sentinel)
        assert engine.analyze() == sentinel

        forced = engine.analyze(force=True)
        assert forced.to_json() == first.to_json()
        assert store.load(build_cache_key(cfg, ledger)) == forced

        store.clear()
        rebuilt = engine.analyze()
        assert rebuilt.to_json() == first.to_json()
