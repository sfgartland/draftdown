"""Descent tracking: the predecessor token each surviving token came from."""

from attribution.config import Config
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.models import (
    AnalysisResult,
    AncestorRef,
    DescentSignals,
    SentenceLineage,
    TaintRoot,
)
from attribution.store import GraphStore

PHRASE = "one two three four five six seven eight nine ten eleven twelve"


def build(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    return cfg, ledger


def analyze(tmp_vault, cfg, ledger):
    with GraphStore(tmp_vault / ".attribution" / "cache" / "graph.sqlite") as store:
        return OriginEngine(cfg, ledger, store).analyze()


def capture_parents(monkeypatch):
    """Record the parent-token map `_analyze_file` returns for every snapshot.

    The map is per-snapshot replay state that no report exposes yet, so the
    spy is the only way to assert on it through the real replay path.
    """
    captured: list[tuple[str, tuple[int | None, ...]]] = []
    original = OriginEngine._analyze_file

    def spy(self, event, path, *args, **kwargs):
        file, parents = original(self, event, path, *args, **kwargs)
        captured.append((path, parents))
        return file, parents

    monkeypatch.setattr(OriginEngine, "_analyze_file", spy)
    return captured


def write(tmp_vault, rel_path, content):
    path = tmp_vault / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_surviving_tokens_map_to_their_previous_snapshot_index(
    tmp_vault, monkeypatch
):
    cfg, ledger = build(tmp_vault)
    write(tmp_vault, "drafts/a.md", "The cat sat on the mat.\n")
    ledger.baseline(cfg)
    write(tmp_vault, "drafts/a.md", "The cat sat quietly on the mat.\n")
    assert ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")

    captured = capture_parents(monkeypatch)
    result = analyze(tmp_vault, cfg, ledger)

    by_path = dict(captured)
    baseline_parents = captured[0][1]
    revision_parents = captured[-1][1]
    assert list(by_path) == ["drafts/a.md"]
    # A baseline has no predecessor snapshot at all.
    assert baseline_parents == (None, None, None, None, None, None, None)
    # "quietly" is new; every other token descends from its baseline index.
    assert revision_parents == (0, 1, 2, None, 3, 4, 5, 6)

    file = next(item for item in result.files if item.path == "drafts/a.md")
    assert file.tokens[3].token.text == "quietly"
    assert len(file.tokens) == len(revision_parents)


def test_unit_match_parents_follow_the_matched_previous_unit_offset(
    tmp_vault, monkeypatch
):
    """Pin `selected.start_token + offset` against the identity map.

    Both sentences move, and each one's previous unit sits at an offset that
    is not its own, so a parent map built from the *current* index instead of
    the matched previous unit's start token cannot produce this tuple.
    """
    cfg, ledger = build(tmp_vault)
    first = "Alpha beta gamma delta."
    second = "One two three four five."
    write(tmp_vault, "drafts/a.md", f"{first} {second}\n")
    ledger.baseline(cfg)
    write(tmp_vault, "drafts/a.md", f"{second} {first}\n")
    assert ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")

    captured = capture_parents(monkeypatch)
    result = analyze(tmp_vault, cfg, ledger)

    revision_parents = captured[-1][1]
    file = next(item for item in result.files if item.path == "drafts/a.md")
    assert [token.token.text for token in file.tokens[:6]] == [
        "One", "two", "three", "four", "five", ".",
    ]
    # Tokens 0-5 are the sentence that stood at 5-10; tokens 6-10 are the one
    # that stood at 0-4. Neither block is the identity map, and the crossing
    # is unreachable by the SequenceMatcher path, which can hold only one of
    # the two blocks equal.
    assert revision_parents == (5, 6, 7, 8, 9, 10, 0, 1, 2, 3, 4)
    assert revision_parents != tuple(range(len(revision_parents)))


def test_cross_file_inheritance_records_no_local_parent(tmp_vault, monkeypatch):
    cfg, ledger = build(tmp_vault)
    write(tmp_vault, "drafts/a.md", f"{PHRASE}.\n")
    write(tmp_vault, "drafts/b.md", "Alpha beta gamma delta.\n")
    ledger.baseline(cfg)
    write(tmp_vault, "drafts/b.md", f"Alpha beta gamma delta. {PHRASE}.\n")
    assert ledger.snapshot(cfg, "drafts/b.md", "human", cfg.agents["human"], "watcher")

    captured = capture_parents(monkeypatch)
    result = analyze(tmp_vault, cfg, ledger)

    revision_parents = captured[-1][1]
    file = next(item for item in result.files if item.path == "drafts/b.md")
    copied = file.tokens[5:]
    # The copied sentence is inherited from drafts/a.md, so it is provenance
    # inheritance rather than local descent: no parent in this path.
    assert [token.token.text for token in copied] == [*PHRASE.split(), "."]
    assert {token.origin.path for token in copied} == {"drafts/a.md"}
    assert revision_parents[:5] == (0, 1, 2, 3, 4)
    assert set(revision_parents[5:]) == {None}


def test_lineage_models_are_frozen_records_with_an_empty_default():
    weaker = DescentSignals(survival=0.2, edit_similarity=0.3, vocabulary=0.4)
    stronger = DescentSignals(survival=0.6, edit_similarity=0.7, vocabulary=0.8)
    assert weaker.dominates(stronger)
    assert not stronger.dominates(weaker)
    assert weaker.dominates(weaker)

    lineage = SentenceLineage(
        path="drafts/a.md",
        sentence_index=0,
        roots=(TaintRoot("c1", "claude", "drafts/a.md", 0, ("the", "cat")),),
        frontiers=((weaker,),),
        ancestry=(AncestorRef("c0", "unknown", "drafts/a.md", ("the", "cat")),),
    )
    assert lineage.roots[0].agent == "claude"
    assert lineage.frontiers[0][0] is weaker

    result = AnalysisResult("tip", (), (), ())
    assert result.lineages == ()
    assert result.to_dict()["lineages"] == ()
