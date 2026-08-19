"""Descent tracking: the predecessor token each surviving token came from."""

from difflib import SequenceMatcher

import pytest

from attribution.config import Config
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.lineage import LineageTracker
from attribution.models import (
    AnalysisResult,
    AncestorRef,
    AttributedToken,
    DescentSignals,
    OriginRef,
    SentenceLineage,
    TaintRoot,
)
from attribution.store import GraphStore
from attribution.tokenizer import tokenize

PATH = "drafts/a.md"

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
        # `_analyze_file` also returns carried lineage (Task 10) as a third
        # element; read positionally and pass the whole result through
        # unchanged so the real caller still gets it, regardless of arity.
        result = original(self, event, path, *args, **kwargs)
        captured.append((path, result[1]))
        return result

    monkeypatch.setattr(OriginEngine, "_analyze_file", spy)
    return captured


def write(tmp_vault, rel_path, content):
    path = tmp_vault / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def commit_paths(cfg, ledger, paths, agent, capture="watcher"):
    """Commit a whole subtree so git reports renames as renames."""
    ledger._git("add", "-A", "--", *paths)
    message = f"test event\n\nAttribution-Agent: {agent}\nAttribution-Capture: {capture}"
    ledger._git("commit", f"--author={cfg.agents[agent]}", "-m", message)
    return ledger._git("rev-parse", "HEAD").stdout.strip()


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


def test_agent_edit_creates_a_taint_root(tmp_vault):
    cfg, ledger = build(tmp_vault)
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("Existing prose stands here.\n")
    ledger.baseline(cfg)
    draft.write_text("Existing prose stands here. Claude added a whole sentence.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    result = analyze(tmp_vault, cfg, ledger)
    lineages = {item.sentence_index: item for item in result.lineages}
    tainted = [item for item in lineages.values() if item.roots]
    assert tainted, "an agent-authored sentence must carry a taint root"
    assert tainted[0].roots[0].agent == "claude"


def test_untouched_human_sentence_has_no_taint_root(tmp_vault):
    cfg, ledger = build(tmp_vault)
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("Human wrote this one alone.\n")
    ledger.baseline(cfg)
    draft.write_text("Human wrote this one alone. And then a second human line.\n")
    ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")

    result = analyze(tmp_vault, cfg, ledger)
    assert all(not item.roots for item in result.lineages)


def test_signals_are_measured_against_the_root_not_the_previous_step(tmp_vault):
    """Twenty trivial edits must not launder identity: each signal compares the
    current sentence to a0 directly, so cumulative drift is what counts."""
    cfg, ledger = build(tmp_vault)
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("Placeholder.\n")
    ledger.baseline(cfg)
    draft.write_text("The argument proceeds by a careful and patient exposition.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")
    for index in range(5):
        draft.write_text(
            f"The argument proceeds by a careful and patient exposition{'!' * (index + 1)}\n"
        )
        ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")

    result = analyze(tmp_vault, cfg, ledger)
    tainted = [item for item in result.lineages if item.roots]
    assert tainted
    frontier = tainted[0].frontiers[0]
    assert frontier, "surviving sentences must accumulate signal history"
    # Punctuation churn leaves the vocabulary essentially intact.
    assert max(signals.vocabulary for signals in frontier) > 0.8


def test_lineages_are_deterministic_across_a_cache_rebuild(tmp_vault):
    cfg, ledger = build(tmp_vault)
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("One sentence here.\n")
    ledger.baseline(cfg)
    draft.write_text("One sentence here. Claude wrote another entirely new one.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    first = analyze(tmp_vault, cfg, ledger).to_json()
    (tmp_vault / ".attribution" / "cache" / "graph.sqlite").unlink()
    second = analyze(tmp_vault, cfg, ledger).to_json()
    assert first == second


def test_taint_root_survives_a_file_rename(tmp_vault):
    """Parent indices point at the pre-rename snapshot, so the tracker has to
    carry a path's sentence state across the rename or every root is lost."""
    cfg, ledger = build(tmp_vault)
    write(tmp_vault, "drafts/a.md", "Placeholder line.\n")
    ledger.baseline(cfg)
    write(tmp_vault, "drafts/a.md", "Claude drafted this careful opening sentence.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")
    (tmp_vault / "drafts" / "a.md").rename(tmp_vault / "drafts" / "b.md")
    commit_paths(cfg, ledger, ("drafts",), "human", "catchup")

    result = analyze(tmp_vault, cfg, ledger)
    assert [item.path for item in result.lineages] == ["drafts/b.md"]
    lineage = result.lineages[0]
    # The root records where the taint happened; the lineage records where the
    # sentence lives now.
    assert lineage.roots[0].agent == "claude"
    assert lineage.roots[0].path == "drafts/a.md"
    assert lineage.frontiers[0], "the rename snapshot must extend the frontier"
    assert lineage.frontiers[0][-1].survival == 1.0


def test_a_root_covers_only_the_agents_own_tokens(tmp_vault):
    """An agent fixing one word roots on that word, not the whole sentence.

    Drives the real engine rather than hand-building tokens: reproducing
    `_inherit_local`'s equal-opcode origin carriage by hand for a precise
    single-word substitution is exactly the kind of logic that could
    silently diverge from the engine it is meant to stand in for.
    """
    cfg, ledger = build(tmp_vault)
    cfg.matching["root_min_tokens"] = 1
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("The organism precedes its parts.\n")
    ledger.baseline(cfg)
    draft.write_text("The organism precedes its members.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    result = analyze(tmp_vault, cfg, ledger)
    lineage = next(item for item in result.lineages if item.roots)
    assert len(lineage.roots) == 1
    assert lineage.roots[0].norms == ("members",)


def test_two_agent_commits_in_one_sentence_mint_two_roots(tmp_vault):
    """Two separate agent commits touching one sentence each get their own
    root, keyed by their own origin group -- not merged into one and not
    dropped once the sentence already carries a root."""
    cfg, ledger = build(tmp_vault)
    cfg.matching["root_min_tokens"] = 1
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("Alpha beta gamma delta epsilon.\n")
    ledger.baseline(cfg)
    draft.write_text("Widescreen beta gamma delta epsilon.\n")
    first_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )
    analyze(tmp_vault, cfg, ledger)
    draft.write_text("Widescreen beta gamma delta zeta.\n")
    second_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )

    result = analyze(tmp_vault, cfg, ledger)
    lineage = next(item for item in result.lineages if item.path == "drafts/a.md")
    assert {root.commit for root in lineage.roots} == {first_commit, second_commit}
    by_commit = {root.commit: root for root in lineage.roots}
    assert by_commit[first_commit].norms == ("widescreen",)
    assert by_commit[second_commit].norms == ("zeta",)


def test_a_root_below_the_floor_is_not_minted(tmp_vault):
    """Three or fewer content words are not a detectable pattern by any
    mechanism, so the default floor (4) must suppress the mint entirely --
    not just shrink it."""
    cfg, ledger = build(tmp_vault)
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("The organism precedes its parts.\n")
    ledger.baseline(cfg)
    draft.write_text("The organism precedes its members.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    result = analyze(tmp_vault, cfg, ledger)
    assert result.lineages == ()


def test_survival_counts_content_tokens_against_the_root_size(tmp_vault):
    """Function words surviving a rewrite must not hold survival up.

    A genuine paraphrase leaves only "a" and "it" aligned to the root by
    norm -- both stopwords -- so content-scoped survival must read 0.0, not
    the 2/16 a lexical-token count would give.
    """
    cfg, ledger = build(tmp_vault)
    cfg.matching["root_min_tokens"] = 1
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("Placeholder.\n")
    ledger.baseline(cfg)
    draft.write_text("The demand sharpens a question it does not answer.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")
    draft.write_text("This requirement makes vivid a problem it leaves open.\n")
    ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")

    result = analyze(tmp_vault, cfg, ledger)
    lineage = next(item for item in result.lineages if item.path == "drafts/a.md")
    assert lineage.frontiers[0][-1].survival == 0.0


def observe_text(tracker, path, commit, agent, text):
    """Drive the tracker directly, with every token authored at `commit`."""
    document = tokenize(text)
    tokens = tuple(
        AttributedToken(token, OriginRef(agent, commit, path, index))
        for index, token in enumerate(document.tokens)
    )
    tracker.observe(
        path, commit, agent, document, tokens, (None,) * len(tokens), None
    )


def test_a_same_event_rename_swap_keeps_each_path_its_own_lineage():
    """Renames resolve as a batch against the pre-rename state, as the engine's
    `_apply_renames` does; applied one at a time, the swap would lose a path."""
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    observe_text(tracker, "drafts/a.md", "c1", "claude", "Alpha prose stands here.\n")
    observe_text(tracker, "drafts/b.md", "c1", "claude", "Beta prose stands here.\n")
    tracker.rename("drafts/a.md", "drafts/b.md")
    tracker.rename("drafts/b.md", "drafts/a.md")

    roots = {item.path: item.roots[0] for item in tracker.result()}
    assert sorted(roots) == ["drafts/a.md", "drafts/b.md"]
    assert roots["drafts/a.md"].norms[0] == "beta"
    assert roots["drafts/b.md"].norms[0] == "alpha"


def _attribute(document, origins):
    """Pair a tokenized document's tokens with chosen (agent, commit) origins."""
    return tuple(
        AttributedToken(token, OriginRef(agent, commit, PATH, index))
        for index, (token, (agent, commit)) in enumerate(zip(document.tokens, origins))
    )


def test_punctuation_only_agent_edit_does_not_mint_a_fresh_root():
    """Fix round 3 (final review, item 6): `_retaints` must look only at
    lexical tokens. A known agent's origin landing on nothing but a
    punctuation token must not mint a new taint root over the whole
    sentence -- doing so discards every drift signal accumulated against
    the real root for an edit that touched no prose at all."""
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    first = tokenize("Alpha beta gamma.\n")
    tracker.observe(
        PATH,
        "c1",
        "claude",
        first,
        _attribute(first, [("claude", "c1")] * 4),
        (None, None, None, None),
        None,
    )
    established = tracker.result()
    assert established[0].roots[0].commit == "c1"
    assert established[0].frontiers == ((),)

    # Second snapshot: the three lexical tokens carry forward their ORIGINAL
    # (root) origin unchanged -- only the trailing punctuation is stamped
    # with this commit, as a punctuation-only agent touch would attribute.
    second = tokenize("Alpha beta gamma!\n")
    tracker.observe(
        PATH,
        "c2",
        "claude",
        second,
        _attribute(second, [("claude", "c1"), ("claude", "c1"), ("claude", "c1"), ("claude", "c2")]),
        (0, 1, 2, None),
        None,
    )

    lineage = tracker.result()[0]
    # The root must still be the ORIGINAL taint commit -- a punctuation-only
    # touch is not a re-taint -- and the frontier must have accumulated a
    # real (non-empty) measurement against it, not been reset to fresh.
    assert lineage.roots[0].commit == "c1"
    assert lineage.ancestry == ()
    assert lineage.frontiers[0] != ()
    signals = lineage.frontiers[0][-1]
    assert signals.survival == 1.0
    assert signals.vocabulary == 1.0


def test_a_unit_with_no_lexical_tokens_mints_no_root():
    """Fix round 3 (final review, item 6): a sentence made entirely of
    punctuation/markup has no lexical tokens to author, so a known agent's
    origin on it must not mint an empty-norm root -- that root would carry
    `norms=()`, which makes every descent signal 0 by arithmetic accident
    rather than by any measured drift."""
    tracker = LineageTracker(frozenset({"claude"}))
    document = tokenize("!!!\n")
    assert all(not token.lexical for token in document.tokens)
    tracker.observe(
        PATH,
        "c1",
        "claude",
        document,
        _attribute(document, [("claude", "c1")] * 3),
        (None, None, None),
        None,
    )

    assert tracker.result() == ()


@pytest.fixture
def _snapshot():
    """Build `LineageTracker.observe` kwargs for one path across a series of
    calls within a single test, computing `parent_tokens` by matching norms
    against the *previous call's* snapshot of the same path.

    This mirrors `engine._inherit_local`'s equal-opcode semantics: a flat
    `SequenceMatcher` over token norms, `equal` opcodes recorded as parent
    indices. It intentionally skips the engine's paragraph/sentence-level
    pre-matching (`_inherit_units`) and cross-file/partial inheritance --
    these tests drive a single path through a single local edit per call, so
    there is nothing for those passes to do that the flat match would not
    already produce. Every token's origin is stamped with the passed-in
    commit/agent (not carried forward from a match), which is simpler than
    the engine and immaterial here: none of these tests measure `_signals`
    (survival), only the `parent_tokens`-driven descendant chase.

    State is closed over per-fixture-instance (function-scoped, so fresh per
    test) rather than being a bare module-level dict, because several tests
    reuse the same path ("a.md") and a leftover previous-snapshot from an
    earlier test would silently corrupt the next test's "no previous"
    assumption on its first call.
    """
    previous_by_path: dict[str, tuple] = {}

    def build(path: str, commit: str, agent: str, text: str) -> dict:
        document = tokenize(text)
        previous_tokens = previous_by_path.get(path)
        parent_tokens: list[int | None] = [None] * len(document.tokens)
        if previous_tokens is not None:
            matcher = SequenceMatcher(
                a=[token.norm for token in previous_tokens],
                b=[token.norm for token in document.tokens],
                autojunk=False,
            )
            for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
                if tag != "equal":
                    continue
                for old_index, new_index in zip(
                    range(old_start, old_end), range(new_start, new_end), strict=True
                ):
                    parent_tokens[new_index] = old_index
        attributed_tokens = tuple(
            AttributedToken(token, OriginRef(agent, commit, path, index))
            for index, token in enumerate(document.tokens)
        )
        previous_by_path[path] = document.tokens
        return {
            "path": path,
            "commit": commit,
            "agent": agent,
            "document": document,
            "attributed_tokens": attributed_tokens,
            "parent_tokens": tuple(parent_tokens),
            "previous_path": None,
        }

    return build


def test_descendants_follow_the_parent_chain(_snapshot):
    """A root's descendant set tracks its tokens forward across a revision."""
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta gamma"))
    tracker.observe(**_snapshot("a.md", "c2", "human", "alpha beta gamma delta"))
    (lineage,) = tracker.result()
    assert len(lineage.descendants[0]) == 3


def test_deleting_root_tokens_shrinks_the_descendant_set(_snapshot):
    """Every lexical token is replaced, but the trailing period is shared, so
    the sentence link (and its root) survives while the root's own
    descendant set -- which never counted the period -- empties out."""
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta gamma."))
    tracker.observe(**_snapshot("a.md", "c2", "human", "wholly different wording."))
    (lineage,) = tracker.result()
    assert lineage.roots[0].commit == "c1"
    assert lineage.descendants[0] == ()


def test_a_merge_unions_both_branches_descendants(_snapshot):
    """A root inherited by two sentences after a split contributes the union
    of both branches' surviving tokens when they re-merge -- never just one.

    Deliberately three snapshots, not two: two *sentences* minted in the same
    commit never share a root (each mints its own, keyed by its own sentence
    index), so a same-commit two-sentence-to-one-sentence collapse would
    carry two distinct roots forward rather than exercising the union branch
    of `_inherit` at all. A genuine shared root requires one sentence to
    split (both children inheriting the one prior root), so it can then
    re-merge. Picking either branch alone here would keep the descendant set
    at 2 tokens; only the union reaches all 4.
    """
    tracker = LineageTracker(frozenset({"claude"}))
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta gamma delta."))
    tracker.observe(**_snapshot("a.md", "c2", "human", "alpha beta. gamma delta."))
    tracker.observe(**_snapshot("a.md", "c3", "human", "alpha beta gamma delta."))
    (lineage,) = tracker.result()
    assert len(lineage.roots) == 1, "both branches must still carry the one shared root"
    assert len(lineage.descendants[0]) == 4
