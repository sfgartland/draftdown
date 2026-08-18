# Palimpsest Phase 3 — Descent Overlay, Lineage, and Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Answer "does this passage still descend from an LLM draft after my revisions?" — not merely "who typed these bytes" — by adding descent edges, taint roots, three similarity signals, a sticky break rule, `attr lineage`, and a static HTML viewer.

**Architecture:** The engine already replays the ledger into a token-origin graph. Phase 3 threads a second derived structure through the same replay: per-sentence descent edges to immediate predecessors, a taint root `a₀` per sentence (its state right after the most recent agent-authored snapshot that touched it), and the three spec signals recomputed at every snapshot the sentence survives into. Thresholds are **never** applied during replay — the engine persists a pruned history of signal triples, and the report layer applies thresholds at read time, so retuning relabels lineage instantly with no rebuild.

**Tech Stack:** Python 3.14, stdlib, existing `draftdown.py` / `tokenizer.py` / `engine.py` / `store.py`, **sacrebleu** (TER), **jinja2** (viewer template), **hypothesis** (property tests), pytest, SQLite.

**Spec:** `docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md` (§§6, 7.1, 9 Phase 3)

## Global Constraints

- Provenance states remain `unknown`, `human`, or a configured named agent. `unknown` is never treated as human or AI. Phase 3 adds no new origin states.
- **Audit mode ignores descent entirely.** `attr audit` semantics must not change: any surviving known-agent-origin token fails, thresholds notwithstanding. Unknown tokens warn, never fail. A Phase 3 change that alters an audit exit code is a bug.
- Thresholds (`surv=0.20`, `edit=0.50`, `vocab=0.50`) live in the **report layer only**. Changing a threshold must relabel lineage with no cache rebuild.
- Descent identity persists while **any** signal exceeds its threshold; it breaks only when **all** fall at or below: `break(s) ⟺ surv ≤ 0.20 ∧ editSim ≤ 0.50 ∧ vocab ≤ 0.50`.
- **Sticky:** once broken, a lineage stays broken. Re-tainting happens only via new agent-origin tokens, which start a **new root**.
- **Multiple roots** (merges): evaluated per root; identity persists if **any** root holds it.
- Comparisons are **root-anchored, never step-chained**: every signal compares the current sentence to `a₀` directly, never to the previous step.
- Determinism is contractual: deleting `.attribution/cache/` and rebuilding yields byte-identical `AnalysisResult.to_json()`. No ML, no randomness, no dict-iteration-order dependence.
- `sacrebleu` must be **version-pinned** — it sits in the engine path and participates in the determinism contract.
- The engine version bumps to `origin-v3`, and every new attribution-deciding module is added to `store._hashed_sources()`.
- Token offsets are zero-based, end-exclusive **Unicode code-point** indices, never UTF-8 byte offsets.
- The viewer is a **pure presentation** of engine output — the same JSON the CLI emits. It computes nothing itself, so it can never disagree with the CLI. It must embed no external resource references (no CDN, no fonts, no remote images).
- Never commit unless the user explicitly asks. Run the vault's tooling from the **vault root**.

## Verification commands

Every task ends with these passing:

```bash
cd scripts
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q
uv run ruff check attribution tests/attribution
```

Baseline at plan time: **173 passed, ruff clean.**

## File Structure

```text
scripts/attribution/
  descent.py        # NEW — pure signal functions; no engine/git/fs coupling
  lineage.py        # NEW — descent-edge + taint-root tracking across replay
  breakrule.py      # NEW — threshold application, stickiness, per-root resolution
  viewer.py         # NEW — AnalysisResult -> self-contained HTML
  templates/
    view.html.j2    # NEW — jinja2 template, inline CSS/JS only
  models.py         # MODIFY — DescentSignals, TaintRoot, SentenceLineage, AncestorRef
  engine.py         # MODIFY — emit parent-token map; drive lineage.py
  store.py          # MODIFY — origin-v3, lineage tables, extended source digest
  reports.py        # MODIFY — descent tier in worklist; fill report columns; lineage report
  cli.py            # MODIFY — attr lineage, attr view
scripts/tests/attribution/
  test_descent.py       # NEW
  test_lineage.py       # NEW
  test_breakrule.py     # NEW
  test_viewer.py        # NEW
  test_descent_integration.py  # NEW
```

`descent.py` owns arithmetic and knows nothing about files or git. `lineage.py` owns identity across snapshots and receives immutable revision data from the engine. `breakrule.py` owns thresholds and is the only module that reads `cfg.thresholds`. `viewer.py` owns rendering and calls no engine code.

---

### Task 1: Descent signal primitives

Pure functions with no engine coupling. This is the arithmetic floor everything else stands on.

**Files:**
- Create: `scripts/attribution/descent.py`
- Create: `scripts/tests/attribution/test_descent.py`
- Modify: `scripts/pyproject.toml`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces:
  - `survival(agent_token_count: int, total_token_count: int) -> float`
  - `edit_similarity(current_norms: tuple[str, ...], root_norms: tuple[str, ...]) -> float`
  - `vocabulary_overlap(current_norms: tuple[str, ...], root_norms: tuple[str, ...]) -> float`
  - `STOPWORDS: frozenset[str]`

- [ ] **Step 1: Add pinned dependencies**

In `scripts/pyproject.toml`, add to `[project] dependencies`:

```toml
    "sacrebleu==2.5.1",
    "jinja2==3.1.6",
```

and to `[dependency-groups] dev`:

```toml
    "hypothesis>=6.140.2",
```

Then run `cd scripts && uv sync`. Verify with:

```bash
cd scripts && .venv/bin/python -c "import sacrebleu, jinja2; print(sacrebleu.__version__, jinja2.__version__)"
```

Expected: `2.5.1 3.1.6`. If `sacrebleu==2.5.1` does not resolve on Python 3.14, pin the newest version that does and record the exact pin in the task's completion note — do not leave it unpinned.

- [ ] **Step 2: Write the failing tests**

Create `scripts/tests/attribution/test_descent.py`:

```python
import pytest

from attribution.descent import (
    edit_similarity,
    survival,
    vocabulary_overlap,
)


def test_survival_is_agent_fraction_of_tokens():
    assert survival(3, 12) == 0.25


def test_survival_of_empty_sentence_is_zero():
    assert survival(0, 0) == 0.0


def test_edit_similarity_of_identical_text_is_one():
    tokens = ("the", "cat", "sat", "on", "the", "mat")
    assert edit_similarity(tokens, tokens) == 1.0


def test_edit_similarity_of_disjoint_text_is_zero():
    assert edit_similarity(("alpha", "beta"), ("gamma", "delta")) == 0.0


def test_edit_similarity_counts_a_block_shift_as_one_operation():
    """TER charges a moved block one edit, so a pure reorder stays high.

    This is the property that distinguishes TER from Levenshtein and the
    reason the spec pins sacrebleu rather than hand-rolling the metric.
    """
    root = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta")
    shifted = ("delta", "epsilon", "zeta", "alpha", "beta", "gamma")
    assert edit_similarity(shifted, root) > 0.5


def test_edit_similarity_is_clamped_to_unit_interval():
    root = ("one",)
    current = tuple(f"w{index}" for index in range(50))
    assert 0.0 <= edit_similarity(current, root) <= 1.0


def test_vocabulary_overlap_is_jaccard_of_content_words():
    # union = {cat, sat, mat, dog}, intersection = {cat, sat, mat}
    assert vocabulary_overlap(
        ("the", "cat", "sat", "on", "the", "mat"),
        ("a", "cat", "sat", "on", "a", "mat", "dog"),
    ) == pytest.approx(3 / 4)


def test_vocabulary_overlap_ignores_word_order():
    left = ("beta", "alpha", "gamma")
    right = ("gamma", "beta", "alpha")
    assert vocabulary_overlap(left, right) == 1.0


def test_vocabulary_overlap_of_stopwords_only_is_zero():
    assert vocabulary_overlap(("the", "of"), ("a", "and")) == 0.0
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_descent.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'attribution.descent'`

- [ ] **Step 4: Implement `descent.py`**

```python
"""Pure descent signals (spec §6.2).

Every function here is a total function of its arguments: no filesystem, no
git, no config.  Thresholds are deliberately absent — they belong to the
report layer so retuning never forces a rebuild.
"""

from __future__ import annotations

from sacrebleu.metrics import TER

# Small built-in list; the spec calls for order-insensitive *content* word
# overlap, so function words would otherwise inflate every comparison.
STOPWORDS: frozenset[str] = frozenset(
    """
    a an the and or but if then than that this these those of in on at to for
    with without from by as is are was were be been being it its it's he she
    they them his her their we our you your i me my not no nor so such can
    could would should may might must do does did have has had there here
    which who whom whose what when where why how all any both each few more
    most other some only own same too very just also
    """.split()
)

_TER = TER()


def survival(agent_token_count: int, total_token_count: int) -> float:
    """Fraction of the sentence's tokens whose origin is an agent."""
    if total_token_count <= 0:
        return 0.0
    return agent_token_count / total_token_count


def edit_similarity(
    current_norms: tuple[str, ...], root_norms: tuple[str, ...]
) -> float:
    """1 − TER of the current sentence against its taint root, clamped.

    TER counts insertions, deletions, substitutions and *block shifts* as one
    operation each (Snover et al.), which is why a reordered sentence stays
    recognisably descended while a rewritten one does not.
    """
    if not root_norms:
        return 0.0
    if current_norms == root_norms:
        return 1.0
    score = _TER.sentence_score(" ".join(current_norms), [" ".join(root_norms)])
    return max(0.0, min(1.0, 1.0 - score.score / 100.0))


def vocabulary_overlap(
    current_norms: tuple[str, ...], root_norms: tuple[str, ...]
) -> float:
    """Jaccard similarity of content words; catches restructured paraphrase."""
    current = {word for word in current_norms if word not in STOPWORDS}
    root = {word for word in root_norms if word not in STOPWORDS}
    union = current | root
    if not union:
        return 0.0
    return len(current & root) / len(union)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_descent.py -q`
Expected: PASS (9 tests)

If `test_edit_similarity_counts_a_block_shift_as_one_operation` fails, do **not** relax the assertion. Check that `TER()` is constructed with default arguments (shifts enabled) and that you passed `(current, root)` in that order — `sentence_score(hypothesis, [reference])` takes the current sentence as hypothesis and the root as reference.

- [ ] **Step 6: Verify the whole suite and lint**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q && uv run ruff check attribution tests/attribution`
Expected: 182 passed, ruff clean.

- [ ] **Step 7: Report completion**

Do not commit. Report the sacrebleu version actually pinned.

---

### Task 2: Descent models and parent-token tracking in the engine

The engine currently discards which *immediate predecessor* token each surviving token came from — origins point at the originating commit, not the previous snapshot. Descent edges need that predecessor map.

**Files:**
- Modify: `scripts/attribution/models.py`
- Modify: `scripts/attribution/engine.py`
- Create: `scripts/tests/attribution/test_lineage.py`

**Interfaces:**
- Consumes: `attribution.descent` (Task 1).
- Produces:
  - `models.DescentSignals(survival: float, edit_similarity: float, vocabulary: float)`
  - `models.TaintRoot(commit: str, agent: str, path: str, sentence_index: int, norms: tuple[str, ...])`
  - `models.AncestorRef(commit: str, agent: str, path: str, norms: tuple[str, ...])`
  - `models.SentenceLineage(path, sentence_index, roots, frontiers, ancestry)` where `roots: tuple[TaintRoot, ...]`, `frontiers: tuple[tuple[DescentSignals, ...], ...]` (one signal frontier per root, parallel to `roots`), `ancestry: tuple[AncestorRef, ...]` oldest-first.
  - `AnalysisResult.lineages: tuple[SentenceLineage, ...]` sorted by `(path, sentence_index)`.
  - `engine.OriginEngine._analyze_file` additionally returns `parent_tokens: tuple[int | None, ...]` — for each new token index, the previous-snapshot token index in the **same path** it inherited from, or `None`.

- [ ] **Step 1: Write the failing parent-token test**

Create `scripts/tests/attribution/test_lineage.py` with this first test. Reuse the `tmp_vault` fixture from `conftest.py` and the `initialized_ledger` helper pattern from `test_ledger.py`:

```python
from attribution.config import Config
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.store import GraphStore


def build(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    return cfg, ledger


def analyze(tmp_vault, cfg, ledger):
    with GraphStore(tmp_vault / ".attribution" / "cache" / "graph.sqlite") as store:
        return OriginEngine(cfg, ledger, store).analyze()


def test_surviving_tokens_map_to_their_previous_snapshot_index(tmp_vault):
    cfg, ledger = build(tmp_vault)
    draft = tmp_vault / "drafts" / "a.md"
    draft.write_text("The cat sat on the mat.\n")
    ledger.baseline(cfg)
    draft.write_text("The cat sat quietly on the mat.\n")
    ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")

    result = analyze(tmp_vault, cfg, ledger)
    lineage = next(item for item in result.lineages if item.path == "drafts/a.md")

    # The sentence descends from the baseline sentence, so it has one ancestor
    # older than itself.
    assert len(lineage.ancestry) >= 1
    assert lineage.ancestry[0].agent == "unknown"
```

- [ ] **Step 2: Run to verify it fails**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_lineage.py -q`
Expected: FAIL — `AttributeError: 'AnalysisResult' object has no attribute 'lineages'`

- [ ] **Step 3: Add the models**

Append to `scripts/attribution/models.py`:

```python
@dataclass(frozen=True)
class DescentSignals:
    """The three spec §6.2 signals, each in [0, 1], measured against one root."""

    survival: float
    edit_similarity: float
    vocabulary: float

    def dominates(self, other: "DescentSignals") -> bool:
        """True when self breaks under every threshold set that breaks other.

        Used to prune the stored frontier: a triple that is componentwise
        less-or-equal than another makes the larger one redundant for the
        sticky break test.
        """
        return (
            self.survival <= other.survival
            and self.edit_similarity <= other.edit_similarity
            and self.vocabulary <= other.vocabulary
        )


@dataclass(frozen=True)
class TaintRoot:
    """A sentence's state immediately after the agent snapshot that tainted it."""

    commit: str
    agent: str
    path: str
    sentence_index: int
    norms: tuple[str, ...]


@dataclass(frozen=True)
class AncestorRef:
    commit: str
    agent: str
    path: str
    norms: tuple[str, ...]


@dataclass(frozen=True)
class SentenceLineage:
    path: str
    sentence_index: int
    roots: tuple[TaintRoot, ...]
    frontiers: tuple[tuple[DescentSignals, ...], ...]
    ancestry: tuple[AncestorRef, ...]
```

Then extend `AnalysisResult` with `lineages: tuple[SentenceLineage, ...] = ()`. Keep it **last** in the field order so existing positional constructions in the engine and store keep working, and keep `to_dict()`/`to_json()` as they are — `asdict` picks the new field up automatically.

- [ ] **Step 4: Thread the parent-token map through the engine**

In `engine.py`, `_analyze_file` currently builds `assigned: list[OriginRef | None]`. Add a parallel `parents: list[int | None] = [None] * len(document.tokens)`.

- In `_inherit_units`, when a unit is matched against `previous` (the same-path prior snapshot), record `parents[new_index] = previous_index` for each token position in the matched unit.
- In `_inherit_local`, the `SequenceMatcher` opcodes already identify equal blocks between the previous token norms and the current ones. For every `equal` block, record `parents[new_index] = previous_index` for each offset in the block.
- Leave `parents` as `None` for tokens that were newly authored or inherited from a *different* path via `_inherit_partial` — cross-file copies are provenance inheritance, not local descent.

Return `parents` alongside the `AnalyzedFile` from `_analyze_file` (change its return type to `tuple[AnalyzedFile, tuple[int | None, ...]]` and update the single call site in `_replay`).

Do **not** yet compute lineages — this step only makes the predecessor map available. Keep `AnalysisResult.lineages` empty so far.

- [ ] **Step 5: Run the existing suite to confirm nothing regressed**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q`
Expected: all prior tests still pass; the new `test_lineage.py` test still fails (lineages is empty). That is correct at this step.

- [ ] **Step 6: Report completion**

Do not commit. Report the exact `_analyze_file` signature you settled on so Task 3 can consume it.

---

### Task 3: Lineage tracking — descent edges, taint roots, signal frontiers

**Files:**
- Create: `scripts/attribution/lineage.py`
- Modify: `scripts/attribution/engine.py`
- Modify: `scripts/tests/attribution/test_lineage.py`

**Interfaces:**
- Consumes: `models.DescentSignals`, `models.TaintRoot`, `models.AncestorRef`, `models.SentenceLineage`, `descent.survival`, `descent.edit_similarity`, `descent.vocabulary_overlap`, and the `parent_tokens` map from Task 2.
- Produces:
  - `lineage.LineageTracker(known_agents: frozenset[str])`
  - `LineageTracker.observe(path, commit, agent, document, attributed_tokens, parent_tokens, previous_path) -> None` — called once per analyzed file per event, in the same publish order the engine already uses.
  - `LineageTracker.rename(previous_path, path) -> None`
  - `LineageTracker.forget(path) -> None`
  - `LineageTracker.result() -> tuple[SentenceLineage, ...]` sorted by `(path, sentence_index)`.

**Design notes the implementer must honour:**

1. **Descent edges.** For each sentence in the new snapshot, its parents are the distinct previous-snapshot sentence indices covering the `parent_tokens` of its own token range. A sentence with no parents is new. Splits and merges naturally yield one-to-many and many-to-one edges.
2. **Taint root.** A sentence's roots are inherited from its parents. If the current event's `agent` is a **known agent** (not `human`, not `unknown`) *and* the sentence contains at least one token whose origin commit is this event's commit, the sentence's roots are **replaced** by a single fresh `TaintRoot` capturing this post-edit state, and its frontier resets to empty. This is the spec's "re-tainting starts a new root through the token layer."
3. **Signals are recomputed against each root at every snapshot the sentence survives into** — root-anchored, never step-chained. Append the resulting `DescentSignals` to that root's frontier.
4. **Frontier pruning.** Before appending, drop any stored triple that the new triple `dominates`, and skip the append if any stored triple already dominates the new one. This keeps the stored history to its Pareto-minimal set, which is provably equivalent to the full history for the sticky break test (Task 4 asserts this).
5. **Determinism.** Sort every collection before emitting. Never iterate a set where order reaches the output.

- [ ] **Step 1: Write the failing tests**

Add to `scripts/tests/attribution/test_lineage.py`:

```python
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
```

- [ ] **Step 2: Run to verify they fail**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_lineage.py -q`
Expected: FAIL — assertions about `roots` / `frontiers` fail because lineages is still empty.

- [ ] **Step 3: Implement `lineage.py`**

Write `LineageTracker` per the design notes above. It holds, per path, the previous snapshot's sentence list with each sentence's roots and frontiers, and rebuilds that state on every `observe`. Keep it free of git and filesystem access — it receives only immutable data.

- [ ] **Step 4: Drive it from the engine**

In `OriginEngine._replay`, construct one `LineageTracker(frozenset(known agents))` where known agents are `cfg.agents` minus `{"human", "unknown"}`. Call `rename`/`forget` alongside the existing `_apply_renames` and deletion handling, and call `observe` inside the existing publish loop — the loop that already guarantees every path in an event sees the same strictly-earlier index. Pass `tracker.result()` into `AnalysisResult`.

- [ ] **Step 5: Run to verify they pass**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_lineage.py -q`
Expected: PASS (5 tests)

- [ ] **Step 6: Verify the whole suite and lint**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q && uv run ruff check attribution tests/attribution`
Expected: all pass, ruff clean. `attr audit` semantics must be untouched — if any `test_reports.py` or `test_cli.py` audit test changed behaviour, that is a bug in this task, not a test to update.

- [ ] **Step 7: Report completion**

Do not commit.

---

### Task 4: Persist lineage, bump the cache generation

Lineage is derived state and must survive a cache hit — and must invalidate when the code that computes it changes.

**Files:**
- Modify: `scripts/attribution/store.py`
- Modify: `scripts/tests/attribution/test_store.py`

**Interfaces:**
- Consumes: `models.SentenceLineage` and friends (Task 2), populated results (Task 3).
- Produces: round-trip persistence such that `store.load(key).to_json() == result.to_json()`.

- [ ] **Step 1: Write the failing test**

Add to `scripts/tests/attribution/test_store.py`, following the construction helpers already in that file:

```python
def test_lineages_round_trip_through_the_cache(tmp_path):
    """A cache hit must return lineage, not silently drop it to ()."""
    # Build an AnalysisResult carrying at least one SentenceLineage with a
    # non-empty root and a two-entry frontier, store it, reload it, and assert
    # to_json() equality.
```

Write that test out in full using the file's existing fixture style — construct a `SentenceLineage` with one `TaintRoot` and a two-element frontier, wrap it in an `AnalysisResult`, `replace` then `load`, and compare `to_json()`.

- [ ] **Step 2: Run to verify it fails**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_store.py -q`
Expected: FAIL — reloaded result has `lineages == ()`.

- [ ] **Step 3: Extend the schema**

Add to `_SCHEMA`, matching the existing cascade discipline exactly (every table keyed to `cache_meta(id)` with `ON DELETE CASCADE`, so the transactional single-graph eviction keeps working):

```sql
CREATE TABLE IF NOT EXISTS lineages (
    id INTEGER PRIMARY KEY,
    cache_id INTEGER NOT NULL REFERENCES cache_meta(id) ON DELETE CASCADE,
    lineage_index INTEGER NOT NULL,
    path TEXT NOT NULL,
    sentence_index INTEGER NOT NULL,
    UNIQUE (cache_id, lineage_index)
);
CREATE TABLE IF NOT EXISTS lineage_roots (
    lineage_id INTEGER NOT NULL REFERENCES lineages(id) ON DELETE CASCADE,
    root_index INTEGER NOT NULL,
    commit_sha TEXT NOT NULL,
    agent TEXT NOT NULL,
    path TEXT NOT NULL,
    sentence_index INTEGER NOT NULL,
    norms_json TEXT NOT NULL,
    PRIMARY KEY (lineage_id, root_index)
);
CREATE TABLE IF NOT EXISTS lineage_signals (
    lineage_id INTEGER NOT NULL REFERENCES lineages(id) ON DELETE CASCADE,
    root_index INTEGER NOT NULL,
    signal_index INTEGER NOT NULL,
    survival REAL NOT NULL,
    edit_similarity REAL NOT NULL,
    vocabulary REAL NOT NULL,
    PRIMARY KEY (lineage_id, root_index, signal_index)
);
CREATE TABLE IF NOT EXISTS lineage_ancestry (
    lineage_id INTEGER NOT NULL REFERENCES lineages(id) ON DELETE CASCADE,
    ancestor_index INTEGER NOT NULL,
    commit_sha TEXT NOT NULL,
    agent TEXT NOT NULL,
    path TEXT NOT NULL,
    norms_json TEXT NOT NULL,
    PRIMARY KEY (lineage_id, ancestor_index)
);
```

Write and read these in `replace()` and `load()` alongside the existing tables, preserving index order on both sides.

- [ ] **Step 4: Bump the generation and widen the source digest**

In `store.py`:

```python
ENGINE_VERSION = "origin-v3"
```

and add to `_hashed_sources()`: `package / "descent.py"`, `package / "lineage.py"`, `package / "breakrule.py"`.

`breakrule.py` does not exist until Task 5. Either create it as an empty placeholder module in this task with a module docstring and nothing else, or add it to the digest in Task 5 — but the digest must list it before Phase 3 is called done, because it decides labels.

- [ ] **Step 5: Run to verify it passes**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q && uv run ruff check attribution tests/attribution`
Expected: all pass, ruff clean.

- [ ] **Step 6: Report completion**

Do not commit.

---

### Task 5: Break rule and report-layer integration

**Files:**
- Create: `scripts/attribution/breakrule.py`
- Create: `scripts/tests/attribution/test_breakrule.py`
- Modify: `scripts/attribution/reports.py`

**Interfaces:**
- Consumes: `models.SentenceLineage`, `models.DescentSignals`, `cfg.thresholds`.
- Produces:
  - `breakrule.is_broken(frontier: tuple[DescentSignals, ...], thresholds: dict[str, float]) -> bool`
  - `breakrule.resolve(lineage: SentenceLineage, thresholds: dict[str, float]) -> tuple[bool, float]` — returns `(descended, max_signal)`. `descended` is True when **any** root still holds identity; `max_signal` is the largest single signal value across the roots that still hold, or `0.0` when none do.

- [ ] **Step 1: Write the failing tests**

Create `scripts/tests/attribution/test_breakrule.py`:

```python
from attribution.breakrule import is_broken, resolve
from attribution.models import DescentSignals, SentenceLineage, TaintRoot

THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


def signals(surv, edit, vocab):
    return DescentSignals(surv, edit, vocab)


def test_identity_persists_while_any_single_signal_is_above_threshold():
    # survival is spent, edit similarity is spent, but vocabulary holds.
    frontier = (signals(0.0, 0.1, 0.9),)
    assert is_broken(frontier, THRESHOLDS) is False


def test_identity_breaks_only_when_every_signal_falls():
    frontier = (signals(0.10, 0.30, 0.40),)
    assert is_broken(frontier, THRESHOLDS) is True


def test_break_is_inclusive_at_the_threshold():
    """The rule is `<=`, so sitting exactly on every threshold breaks."""
    frontier = (signals(0.20, 0.50, 0.50),)
    assert is_broken(frontier, THRESHOLDS) is True


def test_break_is_sticky_across_the_frontier():
    """A sentence that once fell below every threshold stays broken even if a
    later revision pushes a signal back up."""
    frontier = (signals(0.10, 0.10, 0.10), signals(0.90, 0.90, 0.90))
    assert is_broken(frontier, THRESHOLDS) is True


def test_identity_persists_when_any_root_holds_it():
    held = TaintRoot("c1", "claude", "a.md", 0, ("x",))
    lost = TaintRoot("c2", "claude", "a.md", 0, ("y",))
    lineage = SentenceLineage(
        "a.md",
        0,
        (lost, held),
        ((signals(0.0, 0.0, 0.0),), (signals(0.0, 0.0, 0.95),)),
        (),
    )
    descended, max_signal = resolve(lineage, THRESHOLDS)
    assert descended is True
    assert max_signal == 0.95


def test_a_sentence_with_no_roots_is_not_descended():
    lineage = SentenceLineage("a.md", 0, (), (), ())
    assert resolve(lineage, THRESHOLDS) == (False, 0.0)


def test_retuning_thresholds_relabels_without_touching_the_lineage():
    frontier = (signals(0.10, 0.30, 0.40),)
    assert is_broken(frontier, THRESHOLDS) is True
    assert is_broken(frontier, {"surv": 0.05, "edit": 0.20, "vocab": 0.30}) is False
```

- [ ] **Step 2: Run to verify they fail**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_breakrule.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'attribution.breakrule'` (or, if Task 4 left a placeholder, `ImportError` on the names).

- [ ] **Step 3: Implement `breakrule.py`**

```python
"""Threshold application and sticky break resolution (spec §6.3).

This is the only module that reads thresholds.  Keeping them here — out of the
engine and out of the cache key — is what lets the author retune and see the
labels change immediately, with no rebuild.
"""

from __future__ import annotations

from attribution.models import DescentSignals, SentenceLineage


def is_broken(
    frontier: tuple[DescentSignals, ...], thresholds: dict[str, float]
) -> bool:
    """True when the lineage ever fell at or below every threshold at once.

    Sticky by construction: the frontier is the whole history, so a single
    historical break is permanent regardless of later revisions.
    """
    return any(
        signals.survival <= thresholds["surv"]
        and signals.edit_similarity <= thresholds["edit"]
        and signals.vocabulary <= thresholds["vocab"]
        for signals in frontier
    )


def resolve(
    lineage: SentenceLineage, thresholds: dict[str, float]
) -> tuple[bool, float]:
    """Return (still descended, strongest surviving signal) across all roots."""
    best = 0.0
    descended = False
    for frontier in lineage.frontiers:
        if is_broken(frontier, thresholds):
            continue
        descended = True
        for signals in frontier:
            best = max(
                best, signals.survival, signals.edit_similarity, signals.vocabulary
            )
    return descended, (best if descended else 0.0)
```

- [ ] **Step 4: Wire it into the reports**

In `reports.py`:

- `_unit_rows` (the `attr report` backing function) currently hardcodes `"descent": None` and `"max_signal": None`. Replace those with `resolve(...)` output for the lineage matching that unit, formatting `max_signal` to three decimals. A unit spanning several sentences takes the strongest result among them. Extend `status` so a unit with no agent tokens and no unknown tokens but a live descent reads `descended`.
- `WorkItem` gains `descent: bool` and `max_signal: float` (replacing the `None` placeholders on the dataclass at `reports.py:263`), and `worklist` gains a third tier: known-agent spans first, then unknown spans, then **descended** spans. Update `WorklistReport.text` to emit the two new fields.
- `worklist` and `_unit_rows` need `thresholds` passed in; thread `cfg.thresholds` from the CLI call sites.
- **Do not touch `audit`.** Descent must not reach it.

- [ ] **Step 5: Run to verify everything passes**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q && uv run ruff check attribution tests/attribution`
Expected: all pass, ruff clean. Existing audit tests must pass **unmodified**.

- [ ] **Step 6: Report completion**

Do not commit.

---

### Task 6: `attr lineage`

**Files:**
- Modify: `scripts/attribution/reports.py`
- Modify: `scripts/attribution/cli.py`
- Modify: `scripts/tests/attribution/test_cli.py`

**Interfaces:**
- Consumes: `models.SentenceLineage`, `breakrule.resolve`.
- Produces:
  - `reports.lineage(result, path, locator, thresholds) -> LineageReport` with `.text` and `.to_json()`.
  - CLI: `attr lineage <file> <locator> [--json]`, where `locator` is a line number or a substring that must be unique in the file.

- [ ] **Step 1: Write the failing CLI tests**

Add to `scripts/tests/attribution/test_cli.py`, following its existing invocation style:

```python
def test_lineage_resolves_a_line_number_locator(tmp_vault, capsys):
    ...  # build a ledger where Claude authored a sentence on a known line,
         # run main(["lineage", "drafts/a.md", "1"], vault=tmp_vault),
         # assert exit 0 and that the printed chain names the claude commit.


def test_lineage_rejects_an_ambiguous_substring_locator(tmp_vault, capsys):
    ...  # two sentences share the substring; assert exit 2 and that stderr
         # says the locator is ambiguous.


def test_lineage_rejects_a_locator_matching_nothing(tmp_vault, capsys):
    ...  # assert exit 2 and a "not found" message on stderr.
```

Write these out in full against the file's existing helpers.

- [ ] **Step 2: Run to verify they fail**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_cli.py -q`
Expected: FAIL — `invalid choice: 'lineage'` from argparse.

- [ ] **Step 3: Implement the report and the command**

`reports.lineage` renders, oldest-first: each ancestor's commit, agent, and text; then the taint roots with their current signals; then the resolved `descended` / `max_signal`. One line per ancestry step in text mode; full structure under `--json`.

Locator resolution: an all-digits locator is a 1-based line number, matched against the sentence whose token line range contains it; otherwise it is a substring matched against sentence text. Zero matches → exit 2 with "no sentence matches locator"; more than one → exit 2 with "locator is ambiguous". Follow the existing `_report_path` / `_validate_derived_paths` guards so an out-of-scope or uncaptured file behaves like the other commands.

Register the subparser in `main()` next to `blame`, and route it through the same `_result` / drift plumbing the other read commands use.

- [ ] **Step 4: Run to verify they pass**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q && uv run ruff check attribution tests/attribution`
Expected: all pass, ruff clean.

- [ ] **Step 5: Report completion**

Do not commit.

---

### Task 7: `attr view` — self-contained HTML viewer

**Files:**
- Create: `scripts/attribution/viewer.py`
- Create: `scripts/attribution/templates/view.html.j2`
- Create: `scripts/tests/attribution/test_viewer.py`
- Modify: `scripts/attribution/cli.py`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: `AnalysisResult`, `breakrule.resolve`, `cfg.thresholds`.
- Produces:
  - `viewer.render(result, path, thresholds, hooked_agents) -> str` (one file's HTML)
  - `viewer.render_index(result, thresholds, hooked_agents) -> str`
  - `viewer.write(result, cfg, paths, out_dir) -> Path` — writes and returns the entry path.
  - CLI: `attr view [file] [--all] [--open]`, printing the written path.

- [ ] **Step 1: Write the failing tests**

Create `scripts/tests/attribution/test_viewer.py`:

```python
import re

from attribution.viewer import render

_EXTERNAL = re.compile(r"""(?:src|href)\s*=\s*["'](?!#)(?:https?:)?//""", re.I)


def test_rendered_page_references_no_external_resources(sample_result):
    """A strict offline document: no CDN, no fonts, no remote images."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    assert not _EXTERNAL.search(html)


def test_rendered_page_marks_agent_spans_and_unknown_spans_differently(sample_result):
    html = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    assert 'class="origin-claude"' in html
    assert 'class="origin-unknown"' in html


def test_rendered_page_is_byte_stable_for_the_same_result(sample_result):
    """The viewer is a pure function of engine output — the golden-file contract."""
    first = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    second = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    assert first == second


def test_rendered_page_escapes_prose_that_looks_like_markup(sample_result_with_html):
    html = render(sample_result_with_html, "drafts/a.md", THRESHOLDS, ("claude",))
    assert "<script>" not in html
```

Build `sample_result` as a module-level fixture constructing an `AnalysisResult` directly — no git, no ledger — so the viewer tests stay fast and independent of the engine.

- [ ] **Step 2: Run to verify they fail**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution/test_viewer.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'attribution.viewer'`

- [ ] **Step 3: Implement the template and renderer**

`view.html.j2` renders, with **all CSS and JS inline**:

- A **reading pane**: the current draft as prose, each sentence wrapped in a span carrying its origin class (`origin-claude`, `origin-codex`, `origin-unknown`, `origin-human`, `origin-mixed`) and, when descended, a `descended` class plus a `data-signal` attribute for tint scaling.
- A **legend** keying every treatment to its meaning.
- A **detail panel** that fills on sentence click from a `<script type="application/json">` block holding the per-sentence data — the same structure `attr lineage --json` emits: three signals, the taint root text beside the current text, and the ancestry chain.
- **Mode toggles**: blame (every sentence tinted by origin), audit (violations only), worklist (flagged spans ranked). Modes are CSS-class switches over the one embedded dataset, never re-derivations.

Use `jinja2.Environment(autoescape=True)` with a `PackageLoader` or a `FileSystemLoader` rooted at `templates/`. Autoescape is what makes the fourth test pass — do not disable it and do not use `|safe` on prose.

Escape the embedded JSON for `<script>` context by replacing `<` with `<` before insertion.

`render_index` lists scoped files with surviving-token and open-descent counts, linking to each file's page.

`write()` puts pages under `.attribution/report/`. Add `.attribution/report/` to `.gitignore` next to the existing cache/claims entries.

- [ ] **Step 4: Wire up the CLI**

Add `attr view [file] [--all] [--open]` to `main()`, reusing `_paths_for_command`. `--open` calls `webbrowser.open` on the written path. Print the path either way.

- [ ] **Step 5: Run to verify they pass**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q && uv run ruff check attribution tests/attribution`
Expected: all pass, ruff clean.

- [ ] **Step 6: Report completion**

Do not commit.

---

### Task 8: Property tests and live proof of concept

The point of this task is to find out what breaks on real data before any performance work starts.

**Files:**
- Create: `scripts/tests/attribution/test_descent_integration.py`

**Interfaces:**
- Consumes: everything above.
- Produces: a verified end-to-end Phase 3 run against the live vault, read-only.

- [ ] **Step 1: Write the property tests**

Using `hypothesis`, generate random edit sequences (insert / delete / move / split / merge) over a synthetic ledger and assert:

- **Determinism:** rebuild from a deleted cache yields byte-identical `to_json()`.
- **Break stickiness:** for any frontier and any thresholds, prepending a breaking triple keeps `is_broken` True.
- **Break monotonicity:** raising every threshold never turns a broken lineage back into an unbroken one.
- **Frontier equivalence:** for random signal histories and random thresholds, `is_broken(pruned_frontier)` equals `is_broken(full_history)`. This is the correctness proof for the Task 3 pruning rule — if it fails, the pruning is wrong, not the test.

- [ ] **Step 2: Write the synthetic end-to-end story**

Build an unknown baseline; have Claude author a paragraph; revise it lightly as human (identity persists); revise it heavily as human (identity breaks); confirm the break is sticky under a later light edit; have Claude touch it again (a **new** root appears, and the sentence is descended once more). Assert `attr worklist` ranks known-agent above unknown above descended, and that `attr audit` exit codes are **identical** to what they were before Phase 3 for the same fixtures.

- [ ] **Step 3: Run focused and full verification**

```bash
cd scripts
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q
uv run ruff check attribution tests/attribution
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests -q --tb=short
```

The full suite has one pre-existing authorized failure, `tests/test_template_lib.py::test_extract_field_raw_wikilink_with_hash`. Do not modify template code for it.

- [ ] **Step 4: Live proof of concept, read-only**

From the **vault root** (never a subdirectory — and confirm `scripts/attr status` reports `uncaptured drift: 0` first):

```bash
scripts/attr status
scripts/attr stats --json
scripts/attr audit --all --json
scripts/attr worklist "projects/ReSem -- Kants early reception/final-paper/paper-drafting/draft.md" --json
scripts/attr report "projects/ReSem -- Kants early reception/final-paper/paper-drafting/draft.md" --by paragraph
scripts/attr lineage "projects/ReSem -- Kants early reception/final-paper/paper-drafting/draft.md" 32
scripts/attr view "projects/ReSem -- Kants early reception/final-paper/paper-drafting/draft.md"
```

Record the ledger tip before and after and confirm it is unchanged by the analysis itself. The user edits this vault continuously — if the tip moves, attribute it to the watcher capturing concurrent human edits, and say so; never claim the analysis wrote to the ledger.

Expected: the first run misses the `origin-v2` cache, rebuilds under `origin-v3`, and transactionally evicts the old graph.

- [ ] **Step 5: Write the findings report**

Create `docs/superpowers/handoffs/2026-08-18-palimpsest-phase3-poc.md` recording, with real numbers:

- Wall-clock time and peak cache size for the cold `origin-v3` rebuild, versus the `origin-v2` baseline of **3m09s / 301 MB**.
- How many sentences carry a taint root, how many are still descended, and how many broke.
- Whether the break thresholds look right on real prose, with three concrete sentences as evidence — one held, one broken, one borderline.
- Every defect found, with a reproduction.
- A ranked list of performance problems for the follow-up work, distinguishing "slow because the corpus is large" from "slow because the algorithm is wrong."

- [ ] **Step 6: Report completion**

Do not commit.

---

## Self-Review

**Spec coverage:** §6.1 descent edges + taint roots → Tasks 2–3. §6.2 three signals → Task 1, applied in Task 3. §6.3 break rule, stickiness, multiple roots, report-layer thresholds → Task 5. §6.4 calibrate → **deliberately deferred**, per the user's scope decision. §7 `attr lineage` → Task 6; `attr worklist` descent tier → Task 5. §7.1 viewer → Task 7. §7.2 `attr report` descent columns → Task 5. §8 property/integration tests → Task 8.

**Known deferrals:** `attr calibrate` and the optional embedding signal (§6.3, off by default) are out of scope. Incremental cache extension stays deferred to the performance pass that follows this plan.

**Risk the executor should watch:** the frontier-pruning rule in Task 3 is the one genuinely novel piece of reasoning in this plan — it is what reconciles "sticky" with "thresholds live in the report layer." Task 8's frontier-equivalence property test is its proof. If that test fails, fix the pruning, never the test.
