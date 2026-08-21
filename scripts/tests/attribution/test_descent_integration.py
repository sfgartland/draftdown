"""Property and end-to-end proofs for the Phase 3 descent overlay.

Four of the properties here are the ones the plan named; the fifth
(`test_an_empty_frontier_never_reaches_the_open_descent_gate`) tests an
argument the Task 7 reviewer made rather than trusting it -- see the docstring
there for what it actually establishes and what it does not.

The end-to-end story walks one sentence through the whole life the spec
describes -- authored by an agent, revised lightly, revised past recognition,
touched again -- and pins `attr worklist`'s three tiers and `attr audit`'s
pre-Phase-3 exit codes against it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from attribution.breakrule import is_broken, resolve
from attribution.cli import main
from attribution.config import Config
from attribution.disclose import disclose
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.lineage import prune
from attribution.models import AnalysisResult, DescentSignals
from attribution.reports import _is_open_descent, audit, worklist
from attribution.store import GraphStore

THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}
HOOKED_AGENTS = ("claude", "codex")

# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

_unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
_signals = st.builds(DescentSignals, _unit, _unit, _unit)
_history = st.lists(_signals, min_size=0, max_size=10)
_thresholds = st.builds(
    lambda surv, edit, vocab: {"surv": surv, "edit": edit, "vocab": vocab},
    _unit,
    _unit,
    _unit,
)


def _fold(history: tuple[DescentSignals, ...]) -> tuple[DescentSignals, ...]:
    """Accumulate a signal history exactly as `LineageTracker.observe` does."""
    frontier: tuple[DescentSignals, ...] = ()
    for triple in history:
        frontier = prune(frontier, (triple,))
    return frontier


# ---------------------------------------------------------------------------
# Property 4: frontier equivalence -- the correctness proof for the pruning
# ---------------------------------------------------------------------------


@settings(max_examples=400)
@given(history=_history, thresholds=_thresholds)
def test_pruned_frontier_answers_exactly_as_the_full_history(history, thresholds):
    """`is_broken(pruned)` == `is_broken(full history)`, for every threshold set.

    This is what licenses storing a Pareto-minimal frontier instead of every
    triple ever measured.  If it ever fails the pruning rule in
    `attribution.lineage.prune` is wrong -- not this test.
    """
    assert is_broken(_fold(tuple(history)), thresholds) == is_broken(
        tuple(history), thresholds
    )


@settings(max_examples=300)
@given(left=_history, right=_history, thresholds=_thresholds)
def test_merging_two_pruned_frontiers_answers_as_their_concatenation(
    left, right, thresholds
):
    """The merge path (`LineageTracker._inherit`) must be lossless too.

    A split-then-merge unions two branches' frontiers through `prune`; neither
    branch's evidence of drift may be lost, so the merged frontier has to give
    the same verdict as the two histories concatenated.
    """
    merged = prune(_fold(tuple(left)), _fold(tuple(right)))
    assert is_broken(merged, thresholds) == is_broken(
        tuple(left) + tuple(right), thresholds
    )


@settings(max_examples=300)
@given(history=_history, thresholds=_thresholds)
def test_pruning_never_grows_the_frontier_beyond_its_history(history, thresholds):
    """Pruning is a subset operation, so the stored frontier cannot invent drift."""
    frontier = _fold(tuple(history))
    assert set(frontier) <= set(history)
    assert len(frontier) <= max(len(history), 1) or not history


# ---------------------------------------------------------------------------
# Property 2: break stickiness
# ---------------------------------------------------------------------------


@settings(max_examples=300)
@given(
    thresholds=_thresholds,
    fractions=st.tuples(_unit, _unit, _unit),
    tail=_history,
)
def test_a_break_survives_every_later_revision(thresholds, fractions, tail):
    """Once a lineage has broken, no amount of later editing restores identity.

    The breaking triple is constructed at or below every threshold, prepended
    to an arbitrary history, and the accumulated frontier must still report
    broken -- which is what makes `resolve()` refuse to call the sentence
    descended no matter how the author edits it afterwards.
    """
    breaker = DescentSignals(
        min(fractions[0] * thresholds["surv"], thresholds["surv"]),
        min(fractions[1] * thresholds["edit"], thresholds["edit"]),
        min(fractions[2] * thresholds["vocab"], thresholds["vocab"]),
    )
    assert is_broken((breaker,), thresholds)
    frontier = _fold((breaker, *tail))
    assert is_broken(frontier, thresholds)


# ---------------------------------------------------------------------------
# Property 3: break monotonicity in the thresholds
# ---------------------------------------------------------------------------


@settings(max_examples=300)
@given(history=_history, thresholds=_thresholds, deltas=st.tuples(_unit, _unit, _unit))
def test_raising_every_threshold_never_unbreaks_a_lineage(history, thresholds, deltas):
    """Thresholds are upper bounds, so relaxing them can only break more.

    The author is expected to retune these; a retune that made a *broken*
    lineage read as intact again would mean the report layer is not monotone in
    its own knobs, and no calibration exercise on top of it would be meaningful.
    """
    raised = {
        key: min(1.0, thresholds[key] + delta)
        for key, delta in zip(("surv", "edit", "vocab"), deltas, strict=True)
    }
    frontier = _fold(tuple(history))
    if is_broken(frontier, thresholds):
        assert is_broken(frontier, raised)


# ---------------------------------------------------------------------------
# Synthetic ledger machinery for the replay-level properties
# ---------------------------------------------------------------------------

CONFIG_TOML = """\
[scope]
paths = ["drafts/**/*.md"]
include_ignored = true

[agents]
unknown = "Unknown <unknown@attribution>"
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"

[thresholds]
surv = 0.20
edit = 0.50
vocab = 0.50

[matching]
copy_min_tokens = 12
"""

WORDS = (
    "intuition",
    "concept",
    "synthesis",
    "judgement",
    "receptivity",
    "spontaneity",
    "manifold",
    "apperception",
    "schema",
    "reflection",
    "appearance",
    "condition",
    "faculty",
    "principle",
    "ground",
    "limit",
)

DRAFT = "drafts/story.md"


def _make_vault(root: Path) -> tuple[Config, Ledger]:
    """A minimal vault with an unknown baseline already committed."""
    (root / ".attribution").mkdir(parents=True, exist_ok=True)
    (root / ".attribution" / "config.toml").write_text(CONFIG_TOML, encoding="utf-8")
    (root / "drafts").mkdir(exist_ok=True)
    (root / "drafts" / "baseline.md").write_text(
        "Legacy prose predates capture and has no recoverable author.\n",
        encoding="utf-8",
    )
    cfg = Config.load(root)
    ledger = Ledger(root)
    ledger.init()
    ledger.baseline(cfg)
    return cfg, ledger


def _snapshot(cfg: Config, ledger: Ledger, rel: str, text: str, agent: str) -> str | None:
    path = cfg.vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return ledger.snapshot(
        cfg,
        rel,
        agent,
        cfg.agents[agent],
        "hook" if agent in HOOKED_AGENTS else "watcher",
    )


def _analyze(cfg: Config, ledger: Ledger) -> AnalysisResult:
    with GraphStore(cfg.vault / ".attribution" / "cache" / "graph.sqlite") as store:
        return OriginEngine(cfg, ledger, store).analyze()


def _render(sentences: list[list[str]]) -> str:
    return " ".join(" ".join(words) + "." for words in sentences) + "\n"


def _apply(sentences: list[list[str]], op: tuple[str, int, int, tuple[str, ...]]) -> None:
    """Apply one insert / delete / move / split / merge / rewrite in place."""
    kind, first, second, words = op
    count = len(sentences)
    if kind == "insert":
        sentences.insert(first % (count + 1), list(words))
    elif kind == "delete" and count > 1:
        sentences.pop(first % count)
    elif kind == "move" and count > 1:
        moved = sentences.pop(first % count)
        sentences.insert(second % (len(sentences) + 1), moved)
    elif kind == "split" and count:
        index = first % count
        target = sentences[index]
        if len(target) > 2:
            cut = 1 + (second % (len(target) - 1))
            sentences[index : index + 1] = [target[:cut], target[cut:]]
    elif kind == "merge" and count > 1:
        index = first % (count - 1)
        sentences[index : index + 2] = [sentences[index] + sentences[index + 1]]
    elif kind == "rewrite" and count:
        index = first % count
        target = sentences[index]
        at = second % len(target)
        target[at : at + len(words)] = list(words)


_op = st.tuples(
    st.sampled_from(("insert", "delete", "move", "split", "merge", "rewrite")),
    st.integers(min_value=0, max_value=7),
    st.integers(min_value=0, max_value=7),
    st.lists(st.sampled_from(WORDS), min_size=1, max_size=6).map(tuple),
)
_script = st.lists(
    st.tuples(_op, st.sampled_from(("claude", "human", "codex"))),
    min_size=1,
    max_size=6,
)


def _replay_script(root: Path, script) -> AnalysisResult:
    """Run one generated edit script through a real ledger and return the graph."""
    cfg, ledger = _make_vault(root)
    _analyze(cfg, ledger)
    sentences = [list(WORDS[:5]), list(WORDS[5:10])]
    _snapshot(cfg, ledger, DRAFT, _render(sentences), "claude")
    for op, agent in script:
        _apply(sentences, op)
        if not sentences:
            sentences = [list(WORDS[:4])]
        _snapshot(cfg, ledger, DRAFT, _render(sentences), agent)
    return _analyze(cfg, ledger)


# ---------------------------------------------------------------------------
# Property 1: determinism of the whole replay
# ---------------------------------------------------------------------------


@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(script=_script)
def test_replay_is_byte_identical_after_the_cache_is_deleted(tmp_path_factory, script):
    """A deleted cache must be reconstructible byte for byte from the ledger.

    The cache is disposable derived data; if a cold rebuild disagreed with the
    warm read by even one float, every descent number the author reads would
    depend on whether a file happened to be on disk.

    Scope note: both analyses here miss the cache — `_replay_script`'s last
    snapshot moves the ledger tip past whatever the previous `analyze()`
    stored — so this compares *replay against replay*, which is exactly what
    "deterministic given the ledger" means. It does **not** exercise the
    SQLite round-trip; that a stored graph reloads identically is pinned
    separately by `test_store.py::test_store_round_trips_sentence_lineages`.
    """
    root = tmp_path_factory.mktemp("determinism")
    incremental = _replay_script(root, script)
    warm = incremental.to_json().encode("utf-8")

    cache = root / ".attribution" / "cache" / "graph.sqlite"
    cache.unlink()
    cfg = Config.load(root)
    cold = _analyze(cfg, Ledger(root))
    assert cold.to_json().encode("utf-8") == warm


# ---------------------------------------------------------------------------
# Property 5: the empty-frontier semantics the Task 7 reviewer argued away
# ---------------------------------------------------------------------------


def _open_descent_sentences(result: AnalysisResult, path: str) -> list[tuple[int, bool]]:
    """Per lineage-bearing sentence: (index, does the open-descent gate fire?)."""
    file = next(item for item in result.files if item.path == path)
    known = frozenset(HOOKED_AGENTS)
    rows: list[tuple[int, bool]] = []
    for lineage in result.lineages:
        if lineage.path != path:
            continue
        unit = file.sentences[lineage.sentence_index]
        tokens = file.tokens[unit.start_token : unit.end_token]
        agent_tokens = sum(token.origin.agent in known for token in tokens)
        unknown_tokens = sum(token.origin.agent == "unknown" for token in tokens)
        descended, _ = resolve(lineage, THRESHOLDS)
        rows.append(
            (
                lineage.sentence_index,
                _is_open_descent(agent_tokens, unknown_tokens, descended),
            )
        )
    return rows


@settings(
    max_examples=12,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(script=_script)
def test_an_empty_frontier_never_reaches_the_open_descent_gate(
    tmp_path_factory, script
):
    """Search for the Task 7 reviewer's claimed-impossible case, rather than
    assuming it away.

    A freshly re-tainted sentence has an *empty* frontier, and
    `breakrule.is_broken(())` is vacuously False -- so `resolve()` reports
    `descended=True, max_signal=0.0` for it.  The viewer and worklist gate the
    descent treatment behind `_is_open_descent`, i.e. behind "already clean at
    the token layer".  The reviewer argued that gate subsumes the case.  What
    actually makes it true is narrower than the argument given: an empty
    frontier requires a token in the sentence whose `origin.commit` is the
    observing known-agent commit, and the engine only ever mints such an origin
    as the observing agent *or* as `unknown` (a conflicting exact/span match) --
    so at least one of `agent_tokens`/`unknown_tokens` is non-zero, and the gate
    closes.  Note it can be the `unknown` count, not the agent count, which is
    what the reviewer's phrasing missed.

    This asserts the *observable* consequence over generated edit sequences, so
    an engine change that mints a differently-agented origin at the observing
    commit fails here rather than silently opening the gate.  The generator is
    not vacuous: sampling 25 scripts off it produced 60 lineages of which 14
    carried an empty frontier.
    """
    root = tmp_path_factory.mktemp("emptyfrontier")
    result = _replay_script(root, script)
    file = next((item for item in result.files if item.path == DRAFT), None)
    assume(file is not None)
    known = frozenset(HOOKED_AGENTS)
    for lineage in result.lineages:
        if lineage.path != DRAFT or not any(
            frontier == () for frontier in lineage.frontiers
        ):
            continue
        unit = file.sentences[lineage.sentence_index]
        tokens = file.tokens[unit.start_token : unit.end_token]
        agent_tokens = sum(token.origin.agent in known for token in tokens)
        unknown_tokens = sum(token.origin.agent == "unknown" for token in tokens)
        descended, max_signal = resolve(lineage, THRESHOLDS)
        assert descended is True
        # The defect the user asked about: a token-clean sentence that the
        # engine nevertheless reports as descended purely because nothing has
        # been measured against its root yet.
        assert agent_tokens or unknown_tokens, (
            f"empty frontier with no flagged token: sentence "
            f"{lineage.sentence_index} of {DRAFT}, max_signal={max_signal}"
        )
        assert _is_open_descent(agent_tokens, unknown_tokens, descended) is False


def test_an_empty_frontier_reports_descended_at_signal_zero(tmp_path):
    """Pin the reporting inversion an empty frontier produces, so it is visible.

    A sentence the agent has *just written* is maximally descended, but its
    frontier holds no measurement, so `resolve()` returns `max_signal=0.0` --
    the same number a barely-descended sentence would show.  The gate keeps
    this out of the `descended` tier and out of the viewer overlay, so nothing
    is mislabelled today; it is pinned here because the value is still rendered
    in `attr lineage` and `attr report`, where 0.000 reads as "almost gone"
    rather than "not yet measured".
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, "Claude wrote this whole sentence itself.\n", "claude")
    result = _analyze(cfg, ledger)

    lineage = next(item for item in result.lineages if item.path == DRAFT)
    assert lineage.frontiers == ((),)
    descended, max_signal = resolve(lineage, THRESHOLDS)
    assert descended is True
    assert max_signal == 0.0
    assert _open_descent_sentences(result, DRAFT) == [(0, False)]


def test_lineage_and_agent_report_render_the_empty_frontier_as_na_end_to_end(
    tmp_path, capsys
):
    """D4 residual: drive the real engine, not a hand-built `AnalysisResult`,
    through both `attr lineage` and `attr report`'s actual default
    (`by="paragraph"`) -- the two rendering paths named in spec §6/D4 --
    and confirm the empty-frontier signal reaches the CLI as `n/a`, never
    `0.000`, while the JSON/JSONL structs the same commands can emit keep
    the raw `0.0` untouched.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, "Claude wrote this whole sentence itself.\n", "claude")
    _analyze(cfg, ledger)

    exit_code, lineage_json = _cli(capsys, tmp_path, ["lineage", DRAFT, "1"])
    assert exit_code == 0
    assert lineage_json["descended"] is True
    assert lineage_json["max_signal"] == 0.0  # struct/JSON fidelity untouched

    text_code = main(["lineage", DRAFT, "1"], vault=tmp_path)
    captured = capsys.readouterr()
    assert text_code == 0
    assert "n/a" in captured.out
    assert "0.000" not in captured.out

    tsv_code = main(["report", DRAFT], vault=tmp_path)
    report_out = capsys.readouterr().out
    assert tsv_code == 0
    assert "n/a" in report_out
    assert "0.000" not in report_out


# ---------------------------------------------------------------------------
# The end-to-end story
# ---------------------------------------------------------------------------

CLAUDE_SENTENCE = (
    "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda."
)
LIGHT_REVISION = (
    "Alpha beta gamma delta epsilon zeta eta theta iota kappa mu."
)
HEAVY_REVISION = (
    "Rabble poverty recognition estrangement corporation "
    "sovereignty legislature monarch civil society right."
)
STICKY_EDIT = HEAVY_REVISION[:-1] + " indeed."
# Seven new content words in the added clause, clearing the default
# `root_min_tokens` floor (4) -- below it, Claude's touch would not mint at
# all (spec §4's distinctiveness criterion), which is a different scenario
# (see `test_a_root_below_the_floor_is_not_minted` in test_lineage.py). The
# unchanged head ("Rabble ... right") keeps its prior (human) origin, so this
# commit's Claude-origin group is exactly the new clause, not the sentence.
RETAINT = (
    HEAVY_REVISION[:-1]
    + ", filtered now through a wholly new dialectical framework."
)
# Deliberately shares no wording with CLAUDE_SENTENCE: a second file carrying
# the *same* sentence would be resolved by the engine's global exact-unit match
# instead of by local descent, which is its own case (pinned separately in
# `test_an_agent_copy_of_indexed_prose_mints_no_taint_root`).
RETYPED_SENTENCE = (
    "Rabble poverty corporation estrangement sovereignty "
    "legislature monarch bureaucracy society ethical life."
)

RETYPED = "drafts/retyped.md"
BASELINE = "drafts/baseline.md"


def _lineage_for(result: AnalysisResult, path: str, index: int = 0):
    return next(
        item
        for item in result.lineages
        if item.path == path and item.sentence_index == index
    )


def _build_retyped_file(cfg: Config, ledger: Ledger) -> AnalysisResult:
    """Drive `RETYPED` to a sentence that is token-clean yet still descended.

    Claude writes it; a human reverses the word order, which keeps the root's
    vocabulary intact (Jaccard 1.0) while destroying almost every token
    alignment; a second human pass replaces the two tokens that survived.  The
    result is a sentence whose every token reads `human` and whose lineage
    still holds identity -- the only shape that reaches the worklist's third
    tier and the viewer's descent overlay.
    """
    words = RETYPED_SENTENCE.rstrip(".").split()
    _snapshot(cfg, ledger, RETYPED, RETYPED_SENTENCE + "\n", "claude")
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, RETYPED, " ".join(reversed(words)) + ".\n", "human")
    _analyze(cfg, ledger)
    _snapshot(
        cfg,
        ledger,
        RETYPED,
        " ".join(reversed(words)).replace("Rabble", "Pauperism") + "!\n",
        "human",
    )
    return _analyze(cfg, ledger)


def _cli(capsys, vault: Path, argv: list[str]) -> tuple[int, dict]:
    code = main([*argv, "--json"], vault=vault)
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, json.loads(captured.out)


def test_one_sentence_walks_the_whole_descent_story(tmp_path, capsys):
    """Author, revise lightly, revise past recognition, edit again, re-taint.

    Every assertion here is read off the real engine's output -- no
    hand-constructed `AnalysisResult` anywhere -- so this is also the proof
    that each state the spec describes is actually reachable through replay.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)

    # 1. Claude authors the paragraph: a fresh root, nothing measured yet.
    claude_commit = _snapshot(cfg, ledger, DRAFT, CLAUDE_SENTENCE + "\n", "claude")
    authored = _lineage_for(_analyze(cfg, ledger), DRAFT)
    assert [root.agent for root in authored.roots] == ["claude"]
    assert [root.commit for root in authored.roots] == [claude_commit]
    assert authored.frontiers == ((),)
    assert authored.ancestry == ()
    assert resolve(authored, THRESHOLDS) == (True, 0.0)

    # 2. A light human revision: identity plainly persists.
    _snapshot(cfg, ledger, DRAFT, LIGHT_REVISION + "\n", "human")
    revised = _lineage_for(_analyze(cfg, ledger), DRAFT)
    assert [root.commit for root in revised.roots] == [claude_commit]
    light = revised.frontiers[0][0]
    assert light.survival > THRESHOLDS["surv"]
    assert light.edit_similarity > THRESHOLDS["edit"]
    assert light.vocabulary > THRESHOLDS["vocab"]
    descended, signal = resolve(revised, THRESHOLDS)
    assert descended is True
    assert signal > THRESHOLDS["edit"]

    # 3. A heavy human revision: every signal falls, so identity breaks.
    _snapshot(cfg, ledger, DRAFT, HEAVY_REVISION + "\n", "human")
    broken = _lineage_for(_analyze(cfg, ledger), DRAFT)
    assert [root.commit for root in broken.roots] == [claude_commit]
    assert any(
        triple.survival <= THRESHOLDS["surv"]
        and triple.edit_similarity <= THRESHOLDS["edit"]
        and triple.vocabulary <= THRESHOLDS["vocab"]
        for triple in broken.frontiers[0]
    )
    assert resolve(broken, THRESHOLDS) == (False, 0.0)

    # 4. A later light edit must not resurrect it -- the break is sticky.
    _snapshot(cfg, ledger, DRAFT, STICKY_EDIT + "\n", "human")
    sticky = _lineage_for(_analyze(cfg, ledger), DRAFT)
    assert resolve(sticky, THRESHOLDS) == (False, 0.0)
    assert is_broken(sticky.frontiers[0], THRESHOLDS)

    # 5. Claude touches it again: a NEW group root mints alongside the old
    # one -- they coexist rather than replace (spec §4: per-group roots don't
    # supersede; ancestry is written only by Task 10's carriage path, which
    # has not landed yet). The old whole-sentence root is still present --
    # roots are never dropped -- but its descendant set stayed empty (none of
    # its own tokens survived the heavy revision), so it stays broken.
    retaint_commit = _snapshot(cfg, ledger, DRAFT, RETAINT + "\n", "claude")
    retainted = _lineage_for(_analyze(cfg, ledger), DRAFT)
    assert {root.commit for root in retainted.roots} == {claude_commit, retaint_commit}
    by_commit = {
        root.commit: frontier
        for root, frontier in zip(retainted.roots, retainted.frontiers, strict=True)
    }
    assert is_broken(by_commit[claude_commit], THRESHOLDS)
    assert by_commit[retaint_commit] == (), "freshly minted, nothing measured yet"
    assert retainted.ancestry == ()
    # One un-broken root (the fresh mint) is enough for the sentence to read
    # as descended overall -- `resolve` is a disjunction across roots.
    assert resolve(retainted, THRESHOLDS) == (True, 0.0)

    exit_code, report = _cli(capsys, tmp_path, ["lineage", DRAFT, "1"])
    assert exit_code == 0
    assert report["descended"] is True
    assert {root["commit"] for root in report["roots"]} == {claude_commit, retaint_commit}
    assert report["ancestry"] == []
    assert report["agent_tokens"]["claude"] > 0


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Task 8 finding, not in the brief: under per-token descendant tracking "
        "(spec §4.1), a token's origin can only still read `claude` while it "
        "remains part of the local same-path parent chain -- `_inherit_local` "
        "carries origin and `parents[index]` together from the same equal-opcode "
        "match, and `_inherit_units`/`_inherit_partial`'s global/span matches set "
        "origin without ever setting `parents`. So for local (non-copied) descent, "
        "'every current token reads human' and 'the root's descendant set is "
        "empty' are the same condition: the sentence being fully token-clean "
        "necessarily breaks the lineage (0,0,0). `_build_retyped_file`'s "
        "construction destroys the last surviving claude-origin tokens at the "
        "exact step that reaches token-cleanliness, so it now reaches a BROKEN "
        "lineage, not tier 2. This matches spec §6/D6's own finding that the "
        "descended tier is 'nearly unreachable by construction' post-fix -- "
        "Task 11 documents that emptiness rather than restoring reachability. "
        "Reaching tier 2 again would need Task 10's cross-file carriage (a "
        "copy's lineage carried wholesale, decoupled from local per-token "
        "descent), which has not landed yet."
    ),
)
def test_worklist_ranks_agent_above_unknown_above_descended(tmp_path, capsys):
    """The three tiers, all produced by the real engine, in priority order.

    The third tier is the one the token layer cannot see: a sentence whose every
    token now reads `human` but whose lineage still holds identity against a
    Claude root.  Reaching it through replay (rather than a hand-built result)
    is what shows the tier is not dead code.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)

    # Tier 0: prose Claude wrote and nobody has touched.
    _snapshot(cfg, ledger, DRAFT, CLAUDE_SENTENCE + "\n", "claude")
    _analyze(cfg, ledger)

    # Tier 2: reorder (vocabulary survives, alignment does not), then purge the
    # last two Claude-origin tokens.  Word-for-word identity is gone from the
    # token layer while the root's vocabulary is still overwhelmingly present.
    result = _build_retyped_file(cfg, ledger)

    retyped = next(item for item in result.files if item.path == RETYPED)
    assert {token.origin.agent for token in retyped.tokens} == {"human"}
    retyped_lineage = _lineage_for(result, RETYPED)
    assert [root.agent for root in retyped_lineage.roots] == ["claude"]
    descended, signal = resolve(retyped_lineage, THRESHOLDS)
    assert descended is True
    assert signal > THRESHOLDS["vocab"]

    report = worklist(
        result,
        None,
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=cfg.thresholds,
    )
    statuses = [item.status for item in report.items]
    assert "tainted" in statuses
    assert "unknown" in statuses
    assert "descended" in statuses
    ranks = [
        0 if item.agent_tokens else 1 if item.unknown_tokens else 2
        for item in report.items
    ]
    assert ranks == sorted(ranks)
    assert statuses[0] == "tainted"
    assert statuses[-1] == "descended"
    descended_item = report.items[-1]
    assert descended_item.path == RETYPED
    assert descended_item.agent_tokens == 0
    assert descended_item.unknown_tokens == 0
    assert descended_item.descent is True

    exit_code, cli_report = _cli(capsys, tmp_path, ["worklist", "--all"])
    assert exit_code == 0
    assert [item["status"] for item in cli_report["items"]] == statuses


# The pre-Phase-3 `AuditReport.to_dict()` key set, pinned verbatim.  Phase 3
# added descent to worklist/report/lineage/view and to nothing else; an audit
# that grew a descent field would change the meaning of a number the author
# submits with a paper.
_PINNED_PRE_PHASE3_AUDIT_KEYS = frozenset(
    (
        "baseline_unknown_tokens",
        "by_bucket",
        "caveats",
        "conflict_unknown_tokens",
        "drift_paths",
        "exit_code",
        "guarantee_scope",
        "known_agent_tokens",
        "ledger_tip",
        "submitted_known_agent_tokens",
        "submitted_only",
        "submitted_unknown_tokens",
        "totals",
        "unknown_tokens",
    )
)

# Keys the audit gained after that set was pinned, from the correctness pass
# that ran on `master` in parallel with Phase 3: the third `uncertain` agent
# state (config.RESERVED_AGENT_STATES) and the isolated-agent-run note.  They
# are listed separately, and never merged into the pinned literal above, so
# this file keeps stating the thing it exists to state -- the descent overlay
# contributes NO audit key, and any future addition has to be justified here
# by name rather than absorbed silently.
_NON_DESCENT_AUDIT_KEYS = frozenset(
    (
        "agent_fragment_tokens",
        "submitted_uncertain_tokens",
        "uncertain_tokens",
        "unverified_tokens",
    )
)
PRE_PHASE3_AUDIT_KEYS = _PINNED_PRE_PHASE3_AUDIT_KEYS | _NON_DESCENT_AUDIT_KEYS


def test_audit_exit_codes_and_shape_are_unchanged_by_phase_three(tmp_path, capsys):
    """`attr audit` must answer exactly as it did before the descent overlay.

    Descent is advisory; the audit verdict is the one number that goes on a
    submission, and it is defined purely by surviving known-agent tokens at the
    token layer.  A descended-but-token-clean sentence must therefore still
    audit 0.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, CLAUDE_SENTENCE + "\n", "claude")
    _analyze(cfg, ledger)
    result = _build_retyped_file(cfg, ledger)

    expected = {BASELINE: 0, DRAFT: 1, RETYPED: 0}
    for path, code in expected.items():
        exit_code, report = _cli(capsys, tmp_path, ["audit", path])
        assert exit_code == report["exit_code"] == code, path
        # `warning`/`drift` are conditional keys in the pre-Phase-3 shape too.
        assert set(report) - {"warning", "drift"} == PRE_PHASE3_AUDIT_KEYS, path
        assert bool(report["known_agent_tokens"]) is bool(code), path

    # The descended file is token-clean, so the report layer must not be able
    # to talk the audit into a violation.
    direct = audit(
        result,
        (RETYPED,),
        False,
        hooked_agents=HOOKED_AGENTS,
        drift_paths=(),
    )
    assert direct.exit_code == 0
    assert direct.known_agent_tokens == 0

    all_exit, all_report = _cli(capsys, tmp_path, ["audit", "--all"])
    assert all_exit == 1
    assert set(all_report) - {"warning", "drift"} == PRE_PHASE3_AUDIT_KEYS


def test_an_agent_copy_of_indexed_prose_mints_a_taint_root(tmp_path):
    """Inverted from the Phase 3 defect pin (D3): under per-origin-group
    minting (spec Part 2), a root is minted per `(agent, commit)` origin
    group not already covered by an inherited root -- keyed by each token's
    own origin, never by the observing snapshot's commit. So when an agent
    writes a file whose sentence is norm-identical to prose already in the
    global exact-unit index, every token resolves to the *earlier* origin,
    and that earlier `(agent, commit)` group is what gets minted: a root
    anchored at the source authorship, not nothing. Drift is then measured
    from where the prose was actually written, so a later human revision of
    the copy can be reported as descended.

    Reproduction: the same sentence written by Claude into two paths.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    first_commit = _snapshot(cfg, ledger, DRAFT, CLAUDE_SENTENCE + "\n", "claude")
    _analyze(cfg, ledger)
    second_commit = _snapshot(cfg, ledger, RETYPED, CLAUDE_SENTENCE + "\n", "claude")
    result = _analyze(cfg, ledger)

    copied = next(item for item in result.files if item.path == RETYPED)
    # The token layer is right: this is Claude's prose, from the first commit.
    assert {token.origin.agent for token in copied.tokens} == {"claude"}
    assert {token.origin.commit for token in copied.tokens} == {first_commit}
    assert second_commit != first_commit

    # The descent layer now tracks it too -- anchored at the original
    # authorship's commit, not the copy's own (second) commit.
    assert {item.path for item in result.lineages} == {DRAFT, RETYPED}
    copied_lineage = _lineage_for(result, RETYPED)
    assert [root.agent for root in copied_lineage.roots] == ["claude"]
    assert [root.commit for root in copied_lineage.roots] == [first_commit]


@pytest.mark.parametrize("subcommand", ["worklist", "report", "view"])
def test_descent_columns_are_present_only_where_phase_three_added_them(
    tmp_path, capsys, subcommand
):
    """Descent surfaces in the advisory commands and nowhere else."""
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, CLAUDE_SENTENCE + "\n", "claude")
    _analyze(cfg, ledger)

    if subcommand == "worklist":
        exit_code, report = _cli(capsys, tmp_path, ["worklist", DRAFT])
        assert exit_code == 0
        assert all("descent" in item for item in report["items"])
        return
    if subcommand == "report":
        exit_code = main(["report", DRAFT, "--by", "sentence"], vault=tmp_path)
        out = capsys.readouterr().out
        assert exit_code == 0
        assert "descent" in out.splitlines()[0]
        return
    exit_code = main(["view", DRAFT], vault=tmp_path)
    entry = Path(capsys.readouterr().out.strip())
    assert exit_code == 0
    assert entry.exists()
    assert "descen" in entry.read_text(encoding="utf-8").lower()


# ---------------------------------------------------------------------------
# Task 10: lineage survives moves and reintroduction
# ---------------------------------------------------------------------------

# 20 content words apiece, sharing none, so a rewrite from one to the other
# is an unambiguous break under `THRESHOLDS`: zero survival, near-zero edit
# similarity and zero vocabulary overlap.
_AGENT_PARAGRAPH = (
    "Intuition concept synthesis judgement receptivity spontaneity manifold "
    "apperception schema reflection appearance condition faculty principle "
    "ground limit unity diversity understanding cognition."
)
_REWRITTEN_PARAGRAPH = (
    "Rabble poverty recognition estrangement corporation sovereignty "
    "legislature monarch civil society ethical bureaucracy pauperism "
    "alienation labour capital dialectic negation particularity universality."
)


def _commit_paths(cfg: Config, ledger: Ledger, paths: tuple[str, ...], agent: str) -> str:
    """Commit several already-written paths together, as one ledger event.

    Mirrors `test_engine.py`'s helper of the same shape: files must already
    be written to disk (via plain `Path.write_text`, not `_snapshot`) before
    calling this, since `git add -A` picks up whatever is on disk.
    """
    ledger._git("add", "-A", "--", *paths)
    message = f"test event\n\nAttribution-Agent: {agent}\nAttribution-Capture: watcher"
    ledger._git("commit", f"--author={cfg.agents[agent]}", "-m", message)
    return ledger._git("rev-parse", "HEAD").stdout.strip()


def test_a_break_survives_a_cross_file_move(tmp_path):
    """Prose rewritten past the break stays broken when moved to a new file.

    Without carriage, `b.md` mints a fresh root with an empty frontier --
    reading as fully descended -- because `_analyze_file` sets `parents =
    None` for cross-file inheritance and nothing else lets a root inherit.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, "drafts/moved-source.md", _AGENT_PARAGRAPH + "\n", "claude")
    _snapshot(
        cfg, ledger, "drafts/moved-source.md", _REWRITTEN_PARAGRAPH + "\n", "human"
    )
    _snapshot(
        cfg, ledger, "drafts/moved-dest.md", _REWRITTEN_PARAGRAPH + "\n", "human"
    )
    _snapshot(cfg, ledger, "drafts/moved-source.md", "", "human")

    result = _analyze(cfg, ledger)
    moved = [item for item in result.lineages if item.path == "drafts/moved-dest.md"]
    assert moved, "the moved prose must keep a lineage record"
    assert all(is_broken(f, THRESHOLDS) for f in moved[0].frontiers)


def test_a_break_survives_delete_and_reintroduce(tmp_path):
    """A break recorded before a placeholder overwrite survives the
    placeholder's later replacement by the original (broken) wording.

    The placeholder overwrite severs local same-path continuity exactly as a
    real delete-then-recreate would (`_parents` finds nothing either way);
    reintroducing the rewritten paragraph must still find its break through
    the global exact-index candidate, not through same-path history.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    path = "drafts/reintroduced.md"
    _snapshot(cfg, ledger, path, _AGENT_PARAGRAPH + "\n", "claude")
    _snapshot(cfg, ledger, path, _REWRITTEN_PARAGRAPH + "\n", "human")
    _snapshot(cfg, ledger, path, "Nothing to see here today at all.\n", "human")
    _snapshot(cfg, ledger, path, _REWRITTEN_PARAGRAPH + "\n", "human")

    result = _analyze(cfg, ledger)
    (lineage,) = [item for item in result.lineages if item.path == path]
    assert all(is_broken(f, THRESHOLDS) for f in lineage.frontiers)


def test_a_same_event_copy_inherits_the_sources_lineage(tmp_path):
    """A same-commit copy carries the source's *pre-commit* lineage only.

    Spec §12 flags that the `observe`/`_publish` reorder changes what is
    visible within a single event, and asks for this to be pinned rather
    than assumed benign. Here `source.md` gets an unrelated same-commit
    edit (so it is genuinely reprocessed in the same event as the copy,
    not just present from an earlier one) while `copy.md` is created
    holding `source.md`'s *unchanged* first sentence. The copy still finds
    only the commit that minted the root -- the reorder lets `_publish` see
    a file's own just-observed state (needed so a file's own candidate is
    never stale by one commit), but it does not let one file in an event
    see another file's same-event state: `_analyze_file` resolves every
    path's exact-index matches before any file in that event is published,
    regardless of the observe/publish order within the later per-file loop.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    source = "drafts/source.md"
    copy = "drafts/copy.md"
    claude_commit = _snapshot(cfg, ledger, source, _AGENT_PARAGRAPH + "\n", "claude")

    (cfg.vault / source).write_text(
        _AGENT_PARAGRAPH + "\nSomething unrelated mentioned briefly today.\n",
        encoding="utf-8",
    )
    (cfg.vault / copy).parent.mkdir(parents=True, exist_ok=True)
    (cfg.vault / copy).write_text(_AGENT_PARAGRAPH + "\n", encoding="utf-8")
    same_event = _commit_paths(cfg, ledger, (source, copy), "human")

    result = _analyze(cfg, ledger)
    assert same_event == result.ledger_tip
    copied = [item for item in result.lineages if item.path == copy]
    assert copied, "the same-event copy must keep a lineage record"
    assert copied[0].roots[0].commit == claude_commit
    assert copied[0].roots[0].commit != result.ledger_tip
    # A root's `commit`/`agent` alone would not distinguish carriage from a
    # fresh same-commit mint -- Task 8 already keys a fresh mint's group by
    # the token's own origin, so a fresh mint here would *also* show
    # `commit == claude_commit`. `path` is what tells them apart: a fresh
    # mint is anchored at the copy's own home (`copy`); carriage reuses the
    # source's own `TaintRoot` verbatim, `path` and all.
    assert copied[0].roots[0].path == source


# ---------------------------------------------------------------------------
# Task 16: property tests for the new invariants, plus three coverage gaps
# routed here by earlier tasks' reviews
# ---------------------------------------------------------------------------


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(script=_script)
def test_survival_never_exceeds_one(tmp_path_factory, script):
    """Every real `survival` value observed across arbitrary revision
    histories lands in [0, 1].

    The brief for this task specified this property over `_fold(history)`
    for `history` drawn from `_history`/`_signals` (the strategy Properties
    2-4 above reuse) -- but `_signals` already restricts every
    `DescentSignals` field to `[0, 1]` via `_unit`
    (`st.floats(min_value=0.0, max_value=1.0, ...)`) *before* `prune` ever
    sees a value, and `prune` only ever selects among values already handed
    to it -- it computes nothing. So that version cannot fail no matter what
    `descent.survival` actually computes; it is a property about `prune`'s
    output type, not about the bound the brief names ("survival is content
    descendants over content root size, both bounded"). `descent.survival`
    is `agent_token_count / total_token_count`, with NO upper clamp
    (`descent.py`) -- the bound has to hold because the numerator is always
    a subset-derived count (surviving content tokens are always drawn from
    the root's own content tokens), not because the arithmetic enforces it.
    Reusing `_script`/`_replay_script` (Property 1's machinery, further up
    this file) drives the real computation over many generated edit
    histories instead, so this actually exercises `lineage._signals`.

    Manually sampling 25 scripts off this generator produced non-empty
    frontiers in the overwhelming majority of examples (frontiers are only
    empty for a lineage no revision has touched yet), so this is not
    vacuous over the run as a whole even though any single example may
    contribute zero triples.
    """
    root = tmp_path_factory.mktemp("survivalbound")
    result = _replay_script(root, script)
    for lineage in result.lineages:
        for frontier in lineage.frontiers:
            for triple in frontier:
                assert 0.0 <= triple.survival <= 1.0


# Every one of `_AGENT_PARAGRAPH`'s 20 content words survives untouched, in
# order -- so every descendant token still links to its root token and
# `survival` stays maximal -- but four short human clauses are interleaved
# between them. Those insertions fall INSIDE the hull (`lineage.hull_indices`
# bounds `[lo, hi]` over the lowest/highest surviving descendant index, in
# CURRENT position), so `edit_similarity`, measured against the hull, must
# fall while `survival` does not.
_AGENT_PARAGRAPH_WITH_INSERTIONS = (
    "Intuition concept synthesis judgement, one might add here quite "
    "honestly, receptivity spontaneity manifold apperception, though this "
    "reading admittedly needs revision, schema reflection appearance "
    "condition, and here too something new appears, faculty principle "
    "ground limit, as noted several times before, unity diversity "
    "understanding cognition."
)


def test_signals_are_independent(tmp_path):
    """editSim can fall while survival holds -- the property the contiguous
    hull exists to preserve (spec §4.1), and the single most important
    property in this task.

    The parent chain links only norm-identical tokens (verified at all
    three sites spec §4.1 names: `_consume_previous_unit`, `_inherit_local`,
    `_inherit_partial`), so a root's surviving descendants are always an
    order-preserving subsequence of the root with identical norms. If
    `edit_similarity`/`vocabulary_overlap` were measured against that bare
    subsequence instead of `lineage.hull_indices`'s contiguous hull, they
    would be mathematically equal to `survival` -- the three-signal break
    rule would silently collapse into one signal, every threshold the
    author later tunes would be meaningless, and every other test in this
    suite would still pass, because none of them independently re-derive
    what the hull is supposed to contain.

    Confirmed this can actually fail: temporarily rewriting
    `LineageTracker._signals` to compare the bare sorted descendant
    subsequence instead of the hull turns `latest.edit_similarity` into
    exactly `latest.survival` (both computed as `|desc| / |root|`), which
    fails the second assertion below. See the task report for that
    demonstration's captured output.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, _AGENT_PARAGRAPH + "\n", "claude")
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, _AGENT_PARAGRAPH_WITH_INSERTIONS + "\n", "human")
    result = _analyze(cfg, ledger)

    lineage = _lineage_for(result, DRAFT)
    latest = lineage.frontiers[0][-1]
    assert latest.survival > 0.8
    assert latest.edit_similarity < latest.survival


def test_duplicate_sentences_in_one_file_keep_their_lineage(tmp_path):
    """Two verbatim copies of one agent-authored sentence, in one file, both
    keep a lineage record sharing the source root.

    Spec §12 names a related fragility: `_consume_previous_unit` can claim
    the single same-path previous unit for one copy and return `None` for
    the other -- and that is exactly what happens here too, at the LOCAL
    parent-chain layer: only `sentence_index` 0 gets `selected is not None`
    from `_consume_previous_unit` (verified by instrumented run while
    writing this test). What rescues `sentence_index` 1 is Part 3's
    carriage (Task 10): both duplicate sentences query the SAME
    `exact_index[("sentence", norm_hash)]` bucket, which holds exactly one
    candidate carrying the claude root's lineage, so BOTH positions get
    `carried_lineage[position] = candidates[0].lineage` in
    `engine._inherit_units`, and `observe()`'s `if not parents and
    candidate is not None:` branch adopts it for whichever position has no
    local parent -- landing both at the same root.

    This does NOT duplicate the pinned xfail
    (`test_engine.py::test_duplicate_prose_with_colliding_comments_both_keep_their_lineage`,
    spec §12): tracing that test while writing this one found its 5-word
    sentence ("The organism precedes its parts") carries only 3
    NON-STOPWORD tokens ("organism", "precedes", "parts"), one below
    `root_min_tokens`'s default floor of 4 (spec Part 2) -- confirmed by
    replaying that exact single first commit alone, with no duplication at
    all, and finding `result.lineages` already empty. So that xfail's
    CURRENT failure is the minting floor suppressing the root entirely, not
    (or not only) the collision its own docstring names; it still fails
    either way, so the pinned marker is correct to leave untouched, but the
    stated reason may now be stale -- reported to the task owner rather
    than changed here. `_AGENT_PARAGRAPH` (20 content words, far above the
    floor) sidesteps that confound and isolates the collision/carriage
    interaction the brief actually asked for.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    claude_commit = _snapshot(cfg, ledger, DRAFT, _AGENT_PARAGRAPH + "\n", "claude")
    _snapshot(
        cfg,
        ledger,
        DRAFT,
        _AGENT_PARAGRAPH + "\n\n" + _AGENT_PARAGRAPH + "\n",
        "human",
    )
    result = _analyze(cfg, ledger)

    duplicated = [item for item in result.lineages if item.path == DRAFT]
    assert len(duplicated) == 2
    for lineage in duplicated:
        assert [root.commit for root in lineage.roots] == [claude_commit]


# `_REWRITTEN_PARAGRAPH` shares no vocabulary at all with `_AGENT_PARAGRAPH`,
# which is exactly why it is useless for this test: a full replacement drives
# `descendant_offsets` empty at the source (no root token survives to carry),
# so the decode line under test (`destination[offset] for offset in offsets`)
# never runs its body -- the offset-remap bug and its fix produce identical
# (empty) output either way. Keeping the first two content words in place
# gives the carried candidate two real offsets to remap, so the destination's
# far-from-zero token position actually matters.
_PARTIALLY_REWRITTEN_PARAGRAPH = (
    "Intuition concept rabble poverty recognition estrangement corporation "
    "sovereignty legislature monarch civil society ethical bureaucracy "
    "pauperism alienation labour capital dialectic negation particularity "
    "universality."
)


def test_a_break_survives_a_cross_file_move_at_a_different_token_offset(tmp_path):
    """Carriage must remap through each unit's OWN prose-index list, not
    through absolute token indices shared across files (Task 10 review
    finding).

    `engine._publish` encodes a candidate's `descendant_offsets` as
    positions within the SOURCE unit's own prose-index list, and
    `lineage.observe` decodes them via the DESTINATION unit's own
    prose-index list (`CarriedLineage`'s docstring) -- so carriage is
    supposed to work no matter where each sentence sits in its file. Every
    carriage test committed so far, including this test's sibling
    `test_a_break_survives_a_cross_file_move` right above, uses
    single-paragraph, offset-0 files on both ends: the moved sentence
    starts at token index 0 in both source and destination. A regression
    that swapped `observe`'s remap back to reading `descendant_offsets` as
    absolute indices would still pass every one of those tests, because
    offset 0 relative to a unit's own tokens and offset 0 absolute are the
    same number there.

    Here the destination file carries a preamble paragraph the source never
    had, so the moved sentence sits at token offset 33 in the destination
    (confirmed below) versus offset 0 in the source. The source rewrite
    keeps its first two content words ("Intuition concept") in place and
    replaces the rest, so the carried candidate's `descendant_offsets` are
    the SOURCE-relative positions `{0, 1}` -- non-empty, so the decode this
    test targets actually executes. Correctly remapped through the
    destination's own prose-index list, those become the destination's
    absolute token indices `start_token, start_token + 1`; misread as
    already-absolute (the regression under test), they would stay `{0, 1}`
    -- indices that fall inside the PREAMBLE sentence, not this one. Both
    readings pass `target.roots`/`is_broken` unchanged (Task 16 review
    finding: `roots`/`frontiers` are copied wholesale from the candidate in
    the carriage branch, untouched by this decode), so only an assertion on
    `target.descendants` itself distinguishes the two.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    source = "drafts/offset-source.md"
    dest = "drafts/offset-dest.md"
    _snapshot(cfg, ledger, source, _AGENT_PARAGRAPH + "\n", "claude")
    _snapshot(cfg, ledger, source, _PARTIALLY_REWRITTEN_PARAGRAPH + "\n", "human")
    preamble = (
        "This file opens with an unrelated paragraph that the source file "
        "never had, so the moved sentence below starts at a different "
        "token offset here than it did in its source.\n\n"
    )
    _snapshot(
        cfg, ledger, dest, preamble + _PARTIALLY_REWRITTEN_PARAGRAPH + "\n", "human"
    )
    _snapshot(cfg, ledger, source, "", "human")

    result = _analyze(cfg, ledger)
    dest_file = next(item for item in result.files if item.path == dest)
    # The preamble is its own sentence at index 0; the moved sentence is
    # index 1, starting well past token 0 -- confirms this test actually
    # exercises the differing-offset case rather than accidentally landing
    # at offset 0 again.
    assert len(dest_file.sentences) == 2
    assert dest_file.sentences[1].start_token > 0

    moved = [item for item in result.lineages if item.path == dest]
    assert moved, "the moved prose must keep a lineage record"
    target = next(item for item in moved if item.sentence_index == 1)
    assert target.roots, "carriage must still carry a root, not come up empty"
    assert all(is_broken(f, THRESHOLDS) for f in target.frontiers)

    # The only field this decode touches: "Intuition concept" are the
    # source's first two prose tokens (offsets 0, 1), so correctly remapped
    # through the destination's own prose-index list they must land at this
    # sentence's first two absolute token positions -- not at literal 0/1,
    # which would place them in the preamble sentence instead.
    start = dest_file.sentences[1].start_token
    assert target.descendants == ((start, start + 1),)


def test_broken_worklist_can_include_a_sentence_with_surviving_agent_tokens(tmp_path):
    """Falsifies `_broken_worklist`'s former docstring claim that a broken
    sentence is 'by definition token-clean already (nothing agent/unknown
    survives it)' -- Task 13 review finding.

    `_all_roots_broken` (reports.py) asks only whether every MINTED root a
    sentence carries (`record.roots`) has broken; it says nothing about an
    origin group too small to have minted one AT ALL. `root_min_tokens`
    (default 4, spec Part 2) withholds minting from a content-word group
    below that floor, so a small later agent insertion can survive at the
    token layer (INV-1: origin comes from the token layer, never from
    lineage) inside a sentence whose only minted root has already broken.

    Construction: claude authors `_AGENT_PARAGRAPH` (root A, 20 content
    words); a human rewrite to `_REWRITTEN_PARAGRAPH` shares no vocabulary
    with it, breaking root A outright; claude then appends two content
    words ("indeed truly") -- a group of 2, below the floor of 4, so it
    mints no root of its own. The sentence's only root is broken, so
    `worklist(..., broken=True)` selects it -- yet the token layer still
    carries claude-origin tokens.

    The behaviour itself is fine and needed no fix: `_broken_work_item`
    computes `agent_tokens`/`unknown_tokens` off the actual token layer
    (`reports.py`), so the returned `WorkItem` reports the surviving agent
    tokens correctly and INV-1 holds. Only the docstring's confidence was
    wrong; it has been softened in the same commit as this test to say what
    is actually guaranteed, rather than pinning the false claim.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, _AGENT_PARAGRAPH + "\n", "claude")
    _snapshot(cfg, ledger, DRAFT, _REWRITTEN_PARAGRAPH + "\n", "human")
    _snapshot(
        cfg, ledger, DRAFT, _REWRITTEN_PARAGRAPH[:-1] + " indeed truly.\n", "claude"
    )
    result = _analyze(cfg, ledger)

    file = next(item for item in result.files if item.path == DRAFT)
    sentence = file.sentences[0]
    tokens = file.tokens[sentence.start_token : sentence.end_token]
    agent_tokens = sum(token.origin.agent in HOOKED_AGENTS for token in tokens)
    assert agent_tokens > 0, "INV-1: the claude insertion must still read as agent"

    report = worklist(
        result,
        None,
        False,
        hooked_agents=HOOKED_AGENTS,
        thresholds=THRESHOLDS,
        broken=True,
    )
    broken_item = next(item for item in report.items if item.path == DRAFT)
    # The falsifying fact: this item is in the BROKEN view at all, and it is
    # not token-clean.
    assert broken_item.agent_tokens > 0


# The prose half is identical in both strings (the tokenizer's prose buckets
# see "The organism ... nature ." either way), so the parent chain links the
# sentence across the two snapshots and the ONLY thing the agent commit adds
# is an inline `? ...` draftnote -- transparent apparatus under
# `tokenizer.PROSE_BUCKETS`, never submitted.
_HUMAN_SENTENCE = (
    "The organism precedes its constituent parts in the order of nature."
)
_HUMAN_SENTENCE_WITH_AGENT_COMMENT = (
    "The organism precedes its constituent parts in the order of nature "
    "`? consider whether intussusception genuinely licenses this inference "
    "about organic priority`."
)
# A reference footnote body: `proper_footnote` bucket, the OTHER member of
# `PROSE_BUCKETS`. Submitted prose, so it must still mint.
_AGENT_PROPER_FOOTNOTE = (
    "Growth proceeds by intussusception rather than accretion.[^1]\n\n"
    "[^1]: Kant distinguishes mechanical accretion from genuinely organic "
    "intussusceptive growth throughout the third Critique."
)


def test_an_agent_comment_on_human_prose_mints_no_root(tmp_path):
    """Transparent apparatus must not mint a taint root (final review, item 4).

    `lineage.observe`'s mint loop used to partition every LEXICAL token in
    the unit span, which includes the `draftnote`/`apparatus`/
    `inline_footnote` buckets that `tokenizer.prose_indices` exists to
    exclude. On this vault's comment-heavy drafts an agent leaving an inline
    `? ...` note on a human sentence is routine, and it minted a real root
    whose norms were the COMMENT's words, over a sentence whose submitted
    prose the agent never touched -- `attr lineage` then reported
    `descended=True` with a hull spanning the comment.

    It was also internally inconsistent: `engine._publish` encodes carried
    descendant offsets prose-relative and silently drops non-prose
    descendants, so such a root loses its survivors the moment it crosses a
    copy, which then drives a spurious break.

    INV-1 is untouched: the comment's tokens still read `claude` at the token
    layer (asserted below), which is where agent presence lives. Only the
    Layer 2 wording-descent claim is withheld.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, _HUMAN_SENTENCE + "\n", "human")
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, _HUMAN_SENTENCE_WITH_AGENT_COMMENT + "\n", "claude")
    result = _analyze(cfg, ledger)

    file = next(item for item in result.files if item.path == DRAFT)
    comment_tokens = [
        token
        for token in file.tokens
        if token.token.bucket == "draftnote" and token.token.lexical
    ]
    assert comment_tokens, "the fixture must actually produce draftnote tokens"
    assert {token.origin.agent for token in comment_tokens} == {"claude"}
    prose_tokens = [
        token
        for token in file.tokens
        if token.token.bucket == "body" and token.token.lexical
    ]
    assert {token.origin.agent for token in prose_tokens} == {"human"}

    assert [item for item in result.lineages if item.path == DRAFT] == []


def test_an_agent_authored_proper_footnote_still_mints_a_root(tmp_path):
    """The guard on the fix above: `PROSE_BUCKETS` is `{body,
    proper_footnote}`, and a proper footnote is submitted prose. Restricting
    the mint to prose must not cost the `proper_footnote` half.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    claude_commit = _snapshot(
        cfg, ledger, DRAFT, _AGENT_PROPER_FOOTNOTE + "\n", "claude"
    )
    result = _analyze(cfg, ledger)

    file = next(item for item in result.files if item.path == DRAFT)
    footnote_index = next(
        index
        for index, unit in enumerate(file.sentences)
        if file.tokens[unit.start_token].token.bucket == "proper_footnote"
    )
    lineage = _lineage_for(result, DRAFT, footnote_index)
    assert [root.commit for root in lineage.roots] == [claude_commit]
    assert "intussusceptive" in lineage.roots[0].norms


def test_a_bare_sentence_split_breaks_the_tail_over_unmodified_machine_wording(
    tmp_path,
):
    """KNOWN LIMITATION, recorded in spec §4.1's split caveat (final review,
    item 2) -- pinned here so the deferred calibration pass cannot change it
    without also updating the caveat, and so the harm it can do at Layer 3
    stays covered.

    Mechanism: `LineageTracker._advance` restricts a root's surviving
    descendant set to the CURRENT sentence's token range, while `survival`'s
    denominator is the whole root's content size. So each child of a split
    measures its own share against the ENTIRE root. Splitting the last word
    of a 20-content-word agent paragraph into its own sentence -- changing no
    word, only adding a period -- leaves the head live at (0.95, 0.95, 0.95)
    and the tail BROKEN at (0.05, 0.05, 0.05), over verbatim machine text.

    No threshold set fixes it: a split is a deletion-only edit from each
    child's point of view, so the hull equals the descendant subsequence and
    all three signals collapse to one fraction -- visible in the equal
    triples below. The controller ruled the measurement is not to be changed
    here; the caveat plus Critical 1's presentational fix is what ships.

    The second half of this test is that fix, end to end: the tail lands in
    `attr disclose`'s REWRITTEN section, and the section must not present it
    as wording that no longer counts as machine-authored while two claude
    tokens are still sitting in it.
    """
    cfg, ledger = _make_vault(tmp_path)
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, _AGENT_PARAGRAPH + "\n", "claude")
    _analyze(cfg, ledger)
    words = _AGENT_PARAGRAPH.rstrip(".").split()
    split = " ".join(words[:-1]) + ". " + words[-1].capitalize() + ".\n"
    _snapshot(cfg, ledger, DRAFT, split, "human")
    result = _analyze(cfg, ledger)

    head = _lineage_for(result, DRAFT, 0)
    tail = _lineage_for(result, DRAFT, 1)
    assert head.roots == tail.roots, "both children carry the same one root"
    assert not is_broken(head.frontiers[0], THRESHOLDS)
    assert is_broken(tail.frontiers[0], THRESHOLDS)
    tail_signals = tail.frontiers[0][-1]
    # All three collapse to the same fraction -- why no retune helps.
    assert tail_signals.survival == pytest.approx(0.05)
    assert tail_signals.edit_similarity == pytest.approx(0.05)
    assert tail_signals.vocabulary == pytest.approx(0.05)

    file = next(item for item in result.files if item.path == DRAFT)
    unit = file.sentences[1]
    span = file.tokens[unit.start_token : unit.end_token]
    surviving = sum(token.origin.agent in HOOKED_AGENTS for token in span)
    assert surviving == 2, "the broken tail is verbatim claude text"

    report = disclose(
        result, (DRAFT,), hooked_agents=HOOKED_AGENTS, thresholds=THRESHOLDS
    )
    text = report.text
    assert "no longer counts as machine-authored" not in text
    assert "2 agent tokens still present" in text


def test_uncertain_is_never_a_known_agent_to_the_descent_overlay(tmp_path):
    """A capture outage must not mint taint roots or claim an agent.

    `config.RESERVED_AGENT_STATES` gained `uncertain`, and the live vault's
    `[agents]` table lists it, so `frozenset(cfg.agents) - {"human","unknown"}`
    would hand it to `LineageTracker` as a writing agent: outage text would
    mint roots, and `TaintRoot.agent == "uncertain"` would flow into
    `attr lineage` and into disclose's sessions and `_infer_agents`.  Nothing
    in the overlay's own output shows that, which is why it is pinned here.
    """
    cfg, ledger = _make_vault(tmp_path)
    (tmp_path / ".attribution" / "config.toml").write_text(
        CONFIG_TOML.replace(
            "\n[thresholds]",
            '\nuncertain = "Uncertain <uncertain@attribution>"\n\n[thresholds]',
        ),
        encoding="utf-8",
    )
    cfg = Config.load(tmp_path)
    assert "uncertain" in cfg.agents, "the fixture must reproduce the live config"
    _analyze(cfg, ledger)
    _snapshot(cfg, ledger, DRAFT, CLAUDE_SENTENCE + "\n", "uncertain")
    result = _analyze(cfg, ledger)

    assert [
        root.agent for lineage in result.lineages for root in lineage.roots
    ] == []
    assert [
        ancestor.agent
        for lineage in result.lineages
        for ancestor in lineage.ancestry
    ] == []
    # The token layer still records it, so nothing is being hidden -- it is
    # only the *descent* overlay that must not read it as an agent.
    file = next(item for item in result.files if item.path == DRAFT)
    assert {token.origin.agent for token in file.tokens} == {"uncertain"}
