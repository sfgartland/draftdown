# Palimpsest Wording-Descent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the descent overlay measure surviving machine *wording* correctly — fixing unit fragmentation, root granularity, and break survival — and add the forensic and disclosure surfaces the accountability standard needs.

**Architecture:** Three layers with different jobs. Layer 1 (token origins) is forensic and never thresholded. Layer 2 (wording descent) carries per-root descendant sets through a norm-identical parent chain and measures three independent lexical signals against the root. Layer 3 (disclosure) renders what already exists in `AnalysisResult`. Work proceeds warm-path first (independent, and it decouples cache validation from the tokenizer), then unit identity, then roots, then carriage, then reports.

**Tech Stack:** Python 3.12, pytest, hypothesis, sacrebleu 2.5.1 (TER), jinja2 3.1.6, SQLite via stdlib `sqlite3`, ruff, uv.

**Spec:** `docs/superpowers/specs/2026-08-19-palimpsest-unit-identity-and-root-granularity-design.md`

## Global Constraints

- **INV-1 — agent presence comes from the token layer, never from lineage absence.** Every minting rule triggers on token origins, never on the observing snapshot's agent. Copied LLM prose must never read as clean.
- **INV-2 — the descent overlay never perturbs the audit verdict.** `audit()` reads only
  `result.files` token origins and must never touch `result.lineages`; its code path, report
  shape and exit-code semantics stay unchanged. Pinned by
  `test_audit_exit_codes_and_shape_are_unchanged_by_phase_three`, which must pass unmodified at
  every task boundary.

  **Correction (ruled during execution):** this constraint originally read "`audit()` and
  `AuditReport` stay byte-identical to merge-base `e295b9e`". That is wrong for this plan and was
  unsatisfiable: Tasks 3 and 4 change unit identity and therefore change origin assignment in
  some cases *by design*, so audit's NUMBERS legitimately move. The pinned test's own docstring
  scopes the invariant correctly — audit "must answer exactly as it did before the descent
  overlay" — i.e. the guarantee is that the Layer-2 descent machinery never leaks into the
  Layer-1 verdict, not that Layer 1 is frozen. Judge INV-2 by that reading.
- **Every task ends with the full suite green and the attribution package ruff clean.**
  Lint command is `uv run ruff check attribution/ tests/attribution/` — NOT `ruff check .`,
  which reports 149 pre-existing errors elsewhere in `scripts/` that predate this branch and
  are out of scope. No task may end red.
- **Commit per task, on the branch only.** Never commit to `master` or the live vault.
- **`ENGINE_VERSION` ends at `origin-v4`** (Task 17). Do not bump it repeatedly; one generation covers this whole plan.
- **`breakrule.py` stays OUT of `store._hashed_sources()`.** It is pure report layer; hashing it would force a full replay on every threshold retune.
- **Prose = `reports._SUBMITTED_BUCKETS` = `{"body", "proper_footnote"}`.** Do not introduce a second bucket vocabulary.
- **Content words = non-members of `descent.STOPWORDS`.** Do not introduce a second stopword list.
- Baseline at branch tip `65801cc`: **261 attribution tests passing**. `scripts/tests/test_template_lib.py::test_extract_field_raw_wikilink_with_hash` is a **pre-existing, unrelated failure** — it fails on `master` too. Do not fix it, do not count it as breakage.

## Setup (before Task 1)

```bash
cd /home/severingartland/windows/Users/sfgar/Documents/Study/_Zettlekasten
git worktree prune
git worktree add /tmp/palimpsest-wording -b palimpsest-wording palimpsest-phase3
cd /tmp/palimpsest-wording/scripts && uv sync
uv run pytest tests/attribution -q     # expect 261 passed
```

If `/tmp` has been wiped and the branch already exists, use `git worktree add /tmp/palimpsest-wording palimpsest-wording` instead.

## File Structure

| File | Responsibility | Tasks |
|---|---|---|
| `scripts/attribution/store.py` | cache schema, persistence, integrity digest | 1, 2, 9 |
| `scripts/attribution/engine.py` | replay, origin assignment, parent chain, cache validation | 1, 4, 10 |
| `scripts/attribution/tokenizer.py` | prose-scoped units | 3 |
| `scripts/attribution/descent.py` | pure signal primitives | 5 |
| `scripts/attribution/lineage.py` | roots, descendant sets, hulls, frontiers | 6, 7, 8 |
| `scripts/attribution/config.py` | `root_min_tokens` | 6 |
| `scripts/attribution/models.py` | `SentenceLineage` descendant/hull fields, `TaintRoot` contract | 7, 9 |
| `scripts/attribution/reports.py` | hull spans, `--broken`, D4/D6 honesty | 11, 12, 13 |
| `scripts/attribution/runs.py` | **new** — contiguous agent runs (Layer 1) | 14 |
| `scripts/attribution/disclose.py` | **new** — disclosure statement (Layer 3) | 15 |
| `scripts/attribution/cli.py` | subcommands | 12, 14, 15 |
| `scripts/attribution/viewer.py`, `templates/view.html.j2` | hull highlighting | 13 |

Phase boundaries — natural review checkpoints: **warm path** (1–2), **unit identity** (3–4), **roots** (5–9), **carriage** (10), **reports** (11–13), **new surfaces** (14–15), **rollout** (16–17).

---

## Phase 1 — Warm path

### Task 1: Per-file content hash replaces re-tokenisation in cache validation

Today `OriginEngine._cache_matches_events` (`engine.py:82`) calls `_current_sources`, which tokenises all 278 surviving files (46.5 s measured) purely to compare tokens/sentences/paragraphs. `_current_sources` has exactly one caller, so this is pure warm-path waste.

**Files:**
- Modify: `scripts/attribution/store.py` — add `content_sha256` to the `files` table and to store/load
- Modify: `scripts/attribution/engine.py:60-99` — `_cache_matches_events`, `_current_sources`
- Modify: `scripts/attribution/models.py` — `AnalyzedFile` gains `content_sha256: str`
- Test: `scripts/tests/attribution/test_store.py`, `scripts/tests/attribution/test_engine.py`

**Interfaces:**
- Consumes: nothing from earlier tasks.
- Produces: `AnalyzedFile.content_sha256: str` (hex sha256 of the file's UTF-8 content at that snapshot), persisted and round-tripped by `GraphStore`.

- [ ] **Step 1: Write the failing round-trip test**

In `scripts/tests/attribution/test_store.py`:

```python
def test_content_hash_round_trips(tmp_path):
    """The stored graph carries each file's content hash verbatim."""
    result = _result_with_one_file(tmp_path, content="alpha beta gamma\n")
    store_path = tmp_path / "graph.sqlite"
    with GraphStore(store_path) as store:
        store.store(_key(), result)
    with GraphStore(store_path) as store:
        loaded = store.load(_key())
    assert loaded is not None
    assert loaded.files[0].content_sha256 == result.files[0].content_sha256
    assert len(loaded.files[0].content_sha256) == 64
```

Build `_result_with_one_file` and `_key` following the existing helpers at the top of `test_store.py`; do not hand-roll a second fixture style.

- [ ] **Step 2: Run it and confirm it fails**

Run: `uv run pytest tests/attribution/test_store.py::test_content_hash_round_trips -v`
Expected: FAIL — `AnalyzedFile` has no attribute `content_sha256`.

- [ ] **Step 3: Add the field, the column, and the persistence**

`models.py` — add to `AnalyzedFile`:

```python
    content_sha256: str = ""
```

Default `""` so existing constructions keep working within this task; Task 2 removes the default once every construction site sets it.

`store.py` — in the `files` table DDL add `content_sha256 TEXT NOT NULL DEFAULT ''`, add the column to the INSERT column list and the SELECT, and pass it through to the `AnalyzedFile(...)` construction on load.

`engine.py` — where `_analyze_file` constructs its `AnalyzedFile`, set:

```python
        content_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
```

- [ ] **Step 4: Run the test**

Run: `uv run pytest tests/attribution/test_store.py::test_content_hash_round_trips -v`
Expected: PASS

- [ ] **Step 5: Write the failing validation test**

In `scripts/tests/attribution/test_engine.py`:

```python
def test_cache_validation_does_not_tokenize(monkeypatch, tmp_path):
    """A cache hit must not re-tokenize the corpus (46.5s of warm-path waste)."""
    import attribution.engine as engine_module

    calls = []
    real_tokenize = engine_module.tokenize
    monkeypatch.setattr(
        engine_module, "tokenize",
        lambda text: (calls.append(text), real_tokenize(text))[1],
    )
    events = _events_with_one_file(tmp_path, "alpha beta gamma\n")
    cached = _analysis_result_for(events)
    calls.clear()
    assert OriginEngine._cache_matches_events(cached, events) is True
    assert calls == []
```

- [ ] **Step 6: Run it and confirm it fails**

Run: `uv run pytest tests/attribution/test_engine.py::test_cache_validation_does_not_tokenize -v`
Expected: FAIL — `calls` is non-empty, because `_current_sources` tokenises.

- [ ] **Step 7: Rewrite `_cache_matches_events` to compare hashes**

Replace the `expected_files = cls._current_sources(events)` block and the per-path token/sentence/paragraph comparisons with a content-hash comparison. Keep the commit and `ledger_tip` checks exactly as they are.

```python
        expected_files = cls._current_contents(events)
        cached_files = {file.path: file for file in cached.files}
        if len(cached_files) != len(cached.files):
            return False
        if cached_files.keys() != expected_files.keys():
            return False
        for path, (commit, content) in expected_files.items():
            file = cached_files[path]
            if file.commit != commit:
                return False
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if file.content_sha256 != digest:
                return False
        return True
```

Rename `_current_sources` to `_current_contents` and drop its `tokenize` call, returning `dict[str, tuple[str, str]]` of `path -> (commit, content)`. Its survivor-tracking loop is correct and stays byte-for-byte as it is.

- [ ] **Step 8: Run the full suite**

Run: `uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/`
Expected: all pass, ruff clean.

**Correction (ruled during execution):** an earlier draft of this step claimed a pre-existing on-disk cache "fails validation and rebuilds — correct and intended". That is FALSE. `CREATE TABLE IF NOT EXISTS files` cannot add a column to an existing table, and `_discard_incompatible_schema` only inspects `cache_meta`'s columns, so a legacy cache reaches `_insert_file` and raises an uncaught `sqlite3.OperationalError` out of `analyze()`. The parent spec requires an old-schema cache to be "dropped on open rather than allowed to fail the replacement", so schema eviction must see the `files` table too, with a regression test built on a genuine legacy `files` table.

- [ ] **Step 9: Commit**

```bash
git add scripts/attribution/models.py scripts/attribution/store.py scripts/attribution/engine.py scripts/tests/attribution/
git commit -m "perf(attribution): validate the cache by content hash, not re-tokenization"
```

### Task 2: Incremental payload digest

`store._payload_digest` (`store.py:44`) builds `result.to_json()` — a ~270 MiB string — for one SHA-256, on **both** write (`store.py:279`) and read (`store.py:544`). Measured 52.5 s on the read path alone.

**Files:**
- Modify: `scripts/attribution/store.py:44-45`
- Modify: `scripts/attribution/models.py` — remove the `content_sha256` default added in Task 1
- Test: `scripts/tests/attribution/test_store.py`

**Interfaces:**
- Consumes: `AnalyzedFile.content_sha256` from Task 1.
- Produces: `_payload_digest(result) -> str`, same signature, unchanged semantics, no full-payload materialisation.

- [ ] **Step 1: Write the failing test**

```python
def test_payload_digest_matches_json_digest_without_materializing(tmp_path):
    """The incremental digest agrees with the old whole-JSON digest, and never
    builds the payload string."""
    import hashlib
    from attribution import store as store_module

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
```

- [ ] **Step 2: Run it and confirm it fails**

Run: `uv run pytest tests/attribution/test_store.py::test_payload_digest_matches_json_digest_without_materializing -v`
Expected: FAIL — `calls == [1]`.

- [ ] **Step 3: Implement the incremental digest**

The digest must hash exactly the bytes `to_json()` would produce, so it stays comparable with any graph written before this change. `AnalysisResult.to_json` delegates to `_compact_json(self.to_dict())`; hash the same canonical JSON in streaming chunks instead of one string:

```python
def _payload_digest(result: AnalysisResult) -> str:
    digest = hashlib.sha256()
    for chunk in json.JSONEncoder(
        separators=(",", ":"), sort_keys=True, ensure_ascii=False
    ).iterencode(result.to_dict()):
        digest.update(chunk.encode("utf-8"))
    return digest.hexdigest()
```

Read `_compact_json` first and match its separators, `sort_keys` and `ensure_ascii` settings **exactly**. If they differ from the above, use theirs — the test in Step 1 is the arbiter.

- [ ] **Step 4: Run the test**

Run: `uv run pytest tests/attribution/test_store.py::test_payload_digest_matches_json_digest_without_materializing -v`
Expected: PASS

- [ ] **Step 5: Remove the Task 1 default**

In `models.py`, change `content_sha256: str = ""` to `content_sha256: str`, then run the suite and fix every construction site the failure names.

- [ ] **Step 6: Run the full suite and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/store.py scripts/attribution/models.py scripts/tests/attribution/
git commit -m "perf(attribution): hash the cache payload incrementally"
```

---

## Phase 2 — Unit identity

### Task 3: Prose-scoped units in the tokenizer

`tokenizer._units:94` starts a new paragraph whenever `previous.bucket != current.bucket`, and sentences cannot cross a paragraph edge. Measured effect: 46 "sentences" on one line of `draft.md`; 728 units across 122 prose lines.

**Files:**
- Modify: `scripts/attribution/tokenizer.py:28-30` (`_hash_unit`), `:67-81` (`_ends_sentence`), `:84-132` (`_units`)
- Test: `scripts/tests/attribution/test_tokenizer.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `tokenizer.PROSE_BUCKETS: frozenset[str]` and `tokenizer.prose_indices(tokens, start, end) -> tuple[int, ...]`, both used by `engine._inherit_units` in Task 4.

- [ ] **Step 1: Write the failing tests**

```python
def test_an_inline_comment_does_not_split_a_sentence():
    text = "The organism is prior to its parts `? check this` and so precedes them.\n"
    doc = tokenize(text)
    assert len(doc.sentences) == 1


def test_editing_an_inline_comment_leaves_the_sentence_hash_unchanged():
    before = tokenize("The organism is prior to its parts `? check this`.\n")
    after = tokenize("The organism is prior to its parts `? rewritten entirely`.\n")
    assert before.sentences[0].norm_hash == after.sentences[0].norm_hash


def test_an_ellipsis_does_not_end_a_sentence():
    doc = tokenize('He writes "the whole [...] precedes the part" here.\n')
    assert len(doc.sentences) == 1
    assert all(u.end_token - u.start_token > 1 for u in doc.sentences)


def test_body_and_footnote_prose_stay_separate_units():
    text = "Body prose here.\n[^a]: Footnote prose here.\n"
    doc = tokenize(text)
    buckets = {doc.tokens[u.start_token].bucket for u in doc.sentences}
    assert "body" in buckets and "proper_footnote" in buckets
```

- [ ] **Step 2: Run them and confirm they fail**

Run: `uv run pytest tests/attribution/test_tokenizer.py -k "inline_comment or ellipsis or footnote_prose" -v`
Expected: FAIL — the comment case yields several units; the ellipsis case yields bare `.` units.

- [ ] **Step 3: Add the prose vocabulary and helper**

At the top of `tokenizer.py`:

```python
PROSE_BUCKETS: frozenset[str] = frozenset(("body", "proper_footnote"))


def prose_indices(
    tokens: tuple[Token, ...], start: int, end: int
) -> tuple[int, ...]:
    """The indices in `[start, end)` whose bucket is submitted prose.

    Apparatus — comments, draftnotes, inline footnotes, fences — is transparent:
    spanned by a unit but excluded from its identity, so editing a comment never
    perturbs the enclosing sentence.
    """
    return tuple(
        index for index in range(start, end) if tokens[index].bucket in PROSE_BUCKETS
    )
```

- [ ] **Step 4: Hash prose only**

```python
def _hash_unit(tokens: tuple[Token, ...], start: int, end: int) -> str:
    normalized = "\x1f".join(
        tokens[index].norm for index in prose_indices(tokens, start, end)
    )
    return hashlib.blake2b(normalized.encode("utf-8"), digest_size=16).hexdigest()
```

- [ ] **Step 5: Split paragraphs on blank lines and prose-bucket changes only**

In `_units`, replace the split condition:

```python
        previous_prose = previous.bucket in PROSE_BUCKETS
        current_prose = current.bucket in PROSE_BUCKETS
        changed_prose = (
            previous_prose and current_prose and previous.bucket != current.bucket
        )
        if changed_prose or _BLANK_LINE_RE.search(text[previous.end : current.start]):
```

- [ ] **Step 6: Make sentence ending prose-only, and guard the ellipsis**

In the `_units` sentence loop, skip non-prose tokens when testing for an ending:

```python
            if tokens[index].bucket not in PROSE_BUCKETS:
                continue
            if _ends_sentence(text, tokens[index], source_start):
```

In `_ends_sentence`, guard runs of dots.

**Correction (ruled during execution): the code originally given here was wrong.** It marked
EVERY dot in a run as internal, including the one that is genuinely the terminator, so
`'He trailed off.... And then continued.'` collapsed into one sentence. The requirements the
guard must satisfy, verified by test:

- `the whole [...] precedes the part` stays ONE sentence (ellipsis inside a bracketed quotation
  cut — the real case from the author's draft).
- `'He trailed off.... And then continued speaking.'` is TWO sentences.
- `'He trailed off...New sentence begins here.'` is genuinely ambiguous; the implementer decides
  and documents the choice.

A rule satisfying the first two: a dot in a run of two or more is internal unless it is the last
dot of the run AND the run is followed by whitespace-then-capital or end-of-text.

**Also required (ruled during execution):** do not mint a unit whose `prose_indices` is empty.
The trailing-leftover fallback and the paragraph-range construction otherwise produce
apparatus-only "sentences" that all hash to `blake2b(b"")`, the same constant for every such
fragment in the corpus. Assert unit COUNTS in the tests, not just bucket sets — a set-only
assertion passes while the phantom unit exists.

- [ ] **Step 7: Run the tokenizer tests**

Run: `uv run pytest tests/attribution/test_tokenizer.py -v`
Expected: PASS, including every pre-existing test.

- [ ] **Step 8: Run the full suite**

Run: `uv run pytest tests/attribution -q`
Expected: engine and integration tests that assert on unit counts will move. Update **assertions about counts**; do not weaken assertions about behaviour. If a test's intent becomes unclear, stop and flag it rather than guessing.

- [ ] **Step 9: Commit**

```bash
git add scripts/attribution/tokenizer.py scripts/tests/attribution/
git commit -m "fix(attribution): make inline apparatus transparent to unit identity"
```

### Task 4: Prose-index alignment in `_inherit_units`

`_inherit_units` builds `norms` over `range(unit.start_token, unit.end_token)` and walks `candidate.origins[offset]` by position. With Task 3's prose-only hashing, two units can now be norm-identical while differing in their apparatus, so offset alignment must run over prose indices.

**Files:**
- Modify: `scripts/attribution/engine.py` — `_inherit_units`, `_consume_previous_unit`
- Test: `scripts/tests/attribution/test_engine.py`

**Interfaces:**
- Consumes: `tokenizer.prose_indices` from Task 3.
- Produces: unchanged public signatures; `parents` now maps prose token to prose token.

- [ ] **Step 1: Write the failing test**

```python
def test_origins_align_across_a_changed_inline_comment(tmp_path):
    """Two snapshots differing only in an inline comment inherit origins
    position-for-position across the prose."""
    ledger = _ledger(tmp_path)
    ledger.snapshot("draft.md", "The whole precedes the part `? one`.\n", agent="claude")
    ledger.snapshot("draft.md", "The whole precedes the part `? two`.\n", agent="human")
    result = OriginEngine(_config(tmp_path)).analyze()
    prose = [t for t in result.files[0].tokens if t.token.bucket == "body"]
    assert {t.origin.agent for t in prose} == {"claude"}
```

Build `_ledger` and `_config` following the existing helpers in `test_engine.py`.

- [ ] **Step 2: Run it and confirm it fails**

Run: `uv run pytest tests/attribution/test_engine.py::test_origins_align_across_a_changed_inline_comment -v`
Expected: FAIL — some prose tokens read `human`, because offsets slipped against the comment.

- [ ] **Step 3: Walk prose indices in `_inherit_units`**

```python
            indices = prose_indices(
                document.tokens, unit.start_token, unit.end_token
            )
            if any(assigned[index] is not None for index in indices):
                continue
            norms = tuple(document.tokens[index].norm for index in indices)
```

and replace both `for offset, index in enumerate(indices)` loops so they walk that same tuple. For the parent mapping, zip prose indices against the consumed unit's prose indices:

```python
            if selected is not None:
                previous_indices = prose_indices(
                    previous.plain_tokens(), selected.start_token, selected.end_token
                )
                for index, previous_index in zip(indices, previous_indices, strict=True):
                    parents[index] = previous_index
```

`AnalyzedFile.tokens` is a `TokenSequence` of `AttributedToken`, but `prose_indices` takes plain `Token`s. Add this method to `AnalyzedFile` in `models.py`:

```python
    def plain_tokens(self) -> tuple[Token, ...]:
        """The underlying `Token`s, for helpers that read only the token layer."""
        return tuple(attributed.token for attributed in self.tokens)
```

Use `plain_tokens()` at every such site; do not index inline.

- [ ] **Step 4: Make `_consume_previous_unit` compare prose norms**

Its `current_norms` / `previous_norms` comparison must use `prose_indices` on both sides, so it agrees with `_hash_unit`.

- [ ] **Step 5: Run the test, then the suite**

Run: `uv run pytest tests/attribution/test_engine.py::test_origins_align_across_a_changed_inline_comment -v`
Then: `uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/`
Expected: all pass. **`test_audit_exit_codes_and_shape_are_unchanged_by_phase_three` must pass unmodified** — if it fails, an origin-assignment slip has crept in; fix that before proceeding.

- [ ] **Step 6: Commit**

```bash
git add scripts/attribution/engine.py scripts/attribution/models.py scripts/tests/attribution/
git commit -m "fix(attribution): align unit inheritance on prose tokens"
```

---

## Phase 3 — Roots are origin groups

### Task 5: Content-token survival primitive

Measured: through a genuine paraphrase of a 16-token root, the surviving tokens are `['a', 'it']` — zero content tokens. Survival counted over all lexical tokens is propped up by function words.

**Files:**
- Modify: `scripts/attribution/descent.py`
- Test: `scripts/tests/attribution/test_descent.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `descent.content_norms(norms: tuple[str, ...]) -> tuple[str, ...]` — the non-stopword subsequence, order preserved, duplicates kept.

- [ ] **Step 1: Write the failing test**

```python
def test_content_norms_drops_function_words():
    assert content_norms(("the", "organism", "is", "prior")) == ("organism", "prior")


def test_content_norms_keeps_duplicates_and_order():
    assert content_norms(("nature", "and", "nature")) == ("nature", "nature")


def test_content_norms_of_only_function_words_is_empty():
    assert content_norms(("a", "it")) == ()
```

- [ ] **Step 2: Run and confirm failure**

Run: `uv run pytest tests/attribution/test_descent.py -k content_norms -v`
Expected: FAIL — `content_norms` is not defined.

- [ ] **Step 3: Implement**

```python
def content_norms(norms: tuple[str, ...]) -> tuple[str, ...]:
    """The content-word subsequence, order and duplicates preserved.

    Function words are what a rewrite cannot avoid reusing, so counting them
    inflates survival exactly where the standard needs it to fall.
    """
    return tuple(norm for norm in norms if norm not in STOPWORDS)
```

- [ ] **Step 4: Run, then commit**

```bash
uv run pytest tests/attribution/test_descent.py -v && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/descent.py scripts/tests/attribution/test_descent.py
git commit -m "feat(attribution): add the content-word primitive for survival"
```

### Task 6: `root_min_tokens` config

**Files:**
- Modify: `scripts/attribution/config.py:10`
- Test: `scripts/tests/attribution/test_config.py`

**Interfaces:**
- Produces: `config.matching["root_min_tokens"]`, default `4`.

Rationale for `4`: stylometric and watermark tests alike need tens of tokens, and a root below four content words yields signals quantized to {0, ⅓, ½, 1}. This is a starting value, not a calibrated one — §12 of the spec records that it must be re-derived from the corpus once Task 17's rebuild exists.

- [ ] **Step 1: Write the failing test**

```python
def test_root_min_tokens_defaults_to_four(tmp_path):
    cfg = load_config(_vault_with_config(tmp_path, ""))
    assert cfg.matching["root_min_tokens"] == 4


def test_root_min_tokens_is_overridable(tmp_path):
    cfg = load_config(
        _vault_with_config(tmp_path, "[matching]\nroot_min_tokens = 9\n")
    )
    assert cfg.matching["root_min_tokens"] == 9
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_config.py -k root_min -v`

- [ ] **Step 3: Implement.** `DEFAULT_MATCHING = {"copy_min_tokens": 12, "root_min_tokens": 4}`

- [ ] **Step 4: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/config.py scripts/tests/attribution/test_config.py
git commit -m "feat(attribution): add the root_min_tokens matching floor"
```

### Task 7: Per-root descendant sets

The tracker must carry, per root, the current token indices descending from that root's tokens through the parent chain — and union them on merge, or a split-then-remerge drops one branch's survivors.

**Files:**
- Modify: `scripts/attribution/lineage.py` — `_Sentence`, `observe`, `_inherit`
- Modify: `scripts/attribution/models.py` — `SentenceLineage` gains `descendants: tuple[tuple[int, ...], ...]` parallel to `roots`
- Test: `scripts/tests/attribution/test_lineage.py`

**Interfaces:**
- Consumes: `parent_tokens` as `observe` already receives it.
- Produces: `_Sentence.descendants: tuple[frozenset[int], ...]` parallel to `roots`; `SentenceLineage.descendants` as sorted index tuples.

- [ ] **Step 1: Write the failing tests**

```python
def test_descendants_follow_the_parent_chain():
    """A root's descendant set tracks its tokens forward across a revision."""
    tracker = LineageTracker(frozenset({"claude"}))
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta gamma"))
    tracker.observe(**_snapshot("a.md", "c2", "human", "alpha beta gamma delta"))
    (lineage,) = tracker.result()
    assert len(lineage.descendants[0]) == 3


def test_deleting_root_tokens_shrinks_the_descendant_set():
    tracker = LineageTracker(frozenset({"claude"}))
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta gamma"))
    tracker.observe(**_snapshot("a.md", "c2", "human", "wholly different wording"))
    (lineage,) = tracker.result()
    assert lineage.descendants[0] == ()


def test_a_merge_unions_both_branches_descendants():
    """Two parents sharing a root contribute the union, never one branch."""
    tracker = LineageTracker(frozenset({"claude"}))
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta. gamma delta."))
    tracker.observe(**_snapshot("a.md", "c2", "human", "alpha beta gamma delta."))
    (lineage,) = tracker.result()
    assert len(lineage.descendants[0]) == 4
```

Write `_snapshot(path, commit, agent, text)` as a local helper returning the kwargs `observe` takes, tokenising the text and building `AttributedToken`s whose origins are that commit/agent, with `parent_tokens` computed by matching norms against the previous snapshot — mirroring `engine._inherit_local`'s equal-opcode semantics. Put it beside the existing helpers in `test_lineage.py`.

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_lineage.py -k descendant -v`

- [ ] **Step 3: Carry descendants on `_Sentence`**

Add `descendants: tuple[frozenset[int], ...]` to `_Sentence`, parallel to `roots` and `frontiers`. In `observe`, for each inherited root, map the previous descendant set forward through `parent_tokens`:

```python
    @staticmethod
    def _advance(
        previous_descendants: frozenset[int],
        parent_tokens: tuple[int | None, ...],
        start: int,
        end: int,
    ) -> frozenset[int]:
        """Carry a descendant set forward one snapshot through the parent chain."""
        return frozenset(
            index
            for index in range(start, min(end, len(parent_tokens)))
            if parent_tokens[index] in previous_descendants
        )
```

A freshly minted root's descendant set is the indices of its own tokens.

- [ ] **Step 4: Union on merge**

In `_inherit`, alongside `merged[root] = prune(...)`, accumulate `merged_descendants[root] = merged_descendants.get(root, frozenset()) | state_descendants`.

`_inherit` now returns a **four**-tuple, in this order — every caller must be updated to match, and Task 8 depends on this exact shape:

```python
    ) -> tuple[
        tuple[TaintRoot, ...],
        tuple[tuple[DescentSignals, ...], ...],
        tuple[frozenset[int], ...],
        tuple[AncestorRef, ...],
    ]:
```

so `observe`'s call site becomes `roots, frontiers, descendants, ancestry = self._inherit(previous, parents)`. Descendants are returned in the same order as `roots`.

- [ ] **Step 5: Expose on `SentenceLineage`**

Add `descendants: tuple[tuple[int, ...], ...]`, each entry `tuple(sorted(...))` so output stays deterministic.

- [ ] **Step 6: Run tests and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/lineage.py scripts/attribution/models.py scripts/tests/attribution/
git commit -m "feat(attribution): track each root's surviving descendants"
```

### Task 8: Origin-group minting, hull signals, content survival

This is the core change. Read spec §4 and §4.1 in full before starting.

**Files:**
- Modify: `scripts/attribution/lineage.py` — `observe`, `_retaints` (replaced), `_signals`
- Test: `scripts/tests/attribution/test_lineage.py`

**Interfaces:**
- Consumes: `descent.content_norms` (Task 5), `config.matching["root_min_tokens"]` (Task 6), descendant sets (Task 7).
- Produces: `LineageTracker(known_agents, root_min_tokens=4)`; roots minted per `(agent, commit)` origin group.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_root_covers_only_the_agents_own_tokens():
    """An agent fixing one word roots on that word, not the whole sentence."""
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    tracker.observe(**_snapshot("a.md", "c1", "human", "the organism precedes its parts"))
    tracker.observe(**_snapshot_editing("a.md", "c2", "claude",
                                        "the organism precedes its members", changed={4}))
    (lineage,) = tracker.result()
    assert lineage.roots[0].norms == ("members",)


def test_two_agent_commits_in_one_sentence_mint_two_roots():
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    tracker.observe(**_snapshot("a.md", "c1", "claude", "alpha beta"))
    tracker.observe(**_snapshot_editing("a.md", "c2", "claude",
                                        "alpha beta gamma", changed={2}))
    (lineage,) = tracker.result()
    assert {root.commit for root in lineage.roots} == {"c1", "c2"}


def test_a_root_below_the_floor_is_not_minted():
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=4)
    tracker.observe(**_snapshot("a.md", "c1", "human", "the organism precedes its parts"))
    tracker.observe(**_snapshot_editing("a.md", "c2", "claude",
                                        "the organism precedes its members", changed={4}))
    assert tracker.result() == ()


def test_survival_counts_content_tokens_against_the_root_size():
    """Function words surviving a rewrite must not hold survival up."""
    tracker = LineageTracker(frozenset({"claude"}), root_min_tokens=1)
    tracker.observe(**_snapshot("a.md", "c1", "claude",
                                "the demand sharpens a question it does not answer"))
    tracker.observe(**_snapshot("a.md", "c2", "human",
                                "this requirement makes vivid a problem it leaves open"))
    (lineage,) = tracker.result()
    assert lineage.frontiers[0][-1].survival == 0.0
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_lineage.py -k "root_covers or two_agent_commits or below_the_floor or survival_counts" -v`

- [ ] **Step 3: Replace `_retaints` with origin-group minting**

Delete `_retaints`. In `observe`, after `_inherit`, compute the uncovered groups:

```python
        groups: dict[tuple[str, str], list[int]] = {}
        for offset, token in enumerate(tokens):
            if token.origin.agent not in self.known_agents:
                continue
            if not token.token.lexical:
                continue
            groups.setdefault(
                (token.origin.agent, token.origin.commit), []
            ).append(unit.start_token + offset)

        covered = {(root.agent, root.commit) for root in roots}
        for (group_agent, group_commit), token_indices in sorted(groups.items()):
            if (group_agent, group_commit) in covered:
                continue
            norms = tuple(
                attributed_tokens[index].token.norm for index in token_indices
            )
            if len(content_norms(norms)) < self.root_min_tokens:
                continue
            roots = roots + (TaintRoot(group_commit, group_agent, path, index, norms),)
            frontiers = frontiers + ((),)
            descendants = descendants + (frozenset(token_indices),)
```

Do **not** call `_supersede` here. Superseding was the old whole-sentence re-taint's way of retiring a root the new one replaced; per-group roots coexist rather than replace, and ancestry is now only written by Task 10's carriage path.

- [ ] **Step 4: Rewrite `_signals` over root size and the hull**

```python
    @staticmethod
    def _signals(
        attributed_tokens: TokenSequence,
        descendants: frozenset[int],
        root: TaintRoot,
        start: int,
        end: int,
    ) -> DescentSignals:
        """Measure the root's surviving descendants and their hull against a0."""
        root_content = content_norms(root.norms)
        surviving_content = content_norms(
            tuple(attributed_tokens[index].token.norm for index in sorted(descendants))
        )
        if descendants:
            lo, hi = min(descendants), max(descendants)
            hull = tuple(
                attributed_tokens[index].token.norm
                for index in range(max(lo, start), min(hi + 1, end))
                if attributed_tokens[index].token.lexical
            )
        else:
            hull = ()
        return DescentSignals(
            survival(len(surviving_content), len(root_content)),
            edit_similarity(hull, root.norms),
            vocabulary_overlap(hull, root.norms),
        )
```

An empty descendant set gives an empty hull, hence `(0, 0, 0)` — the break.

- [ ] **Step 5: Thread `root_min_tokens` from config**

`LineageTracker.__init__` takes `root_min_tokens: int = 4`; `engine` passes `config.matching["root_min_tokens"]` at construction.

- [ ] **Step 6: Run the full suite**

Run: `uv run pytest tests/attribution -q`
Expected: pre-existing lineage tests written against whole-sentence roots will fail on **values**. Update the expected values; do not weaken the assertions. `test_an_agent_copy_of_indexed_prose_mints_no_taint_root` is expected to fail — it pins behaviour this task deliberately changes. Mark it `xfail` with a reason pointing at Task 11, which inverts it properly.

- [ ] **Step 7: Commit**

```bash
git add scripts/attribution/lineage.py scripts/attribution/engine.py scripts/tests/attribution/
git commit -m "feat(attribution): root on origin groups and measure against the hull"
```

### Task 9: Persist descendants

**Files:**
- Modify: `scripts/attribution/store.py` — `lineages` table gains `descendants_json`
- Test: `scripts/tests/attribution/test_store.py`

- [ ] **Step 1: Write the failing round-trip test**

```python
def test_descendants_round_trip(tmp_path):
    result = _result_with_lineage(tmp_path, descendants=((1, 2, 5),))
    store_path = tmp_path / "graph.sqlite"
    with GraphStore(store_path) as store:
        store.store(_key(), result)
    with GraphStore(store_path) as store:
        loaded = store.load(_key())
    assert loaded.lineages[0].descendants == ((1, 2, 5),)
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_store.py::test_descendants_round_trip -v`

- [ ] **Step 3: Add `descendants_json TEXT NOT NULL DEFAULT '[]'` to the `lineages` DDL**, add it to `_insert_lineages`' column list and to the SELECT, serialising as a JSON array of arrays.

- [ ] **Step 4: Run the suite and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/store.py scripts/tests/attribution/test_store.py
git commit -m "feat(attribution): persist per-root descendant sets"
```

---

## Phase 4 — Carriage

### Task 10: Lineage survives moves and reintroduction

Without this, a break does not survive relocation: `_analyze_file` sets `parents = None` for cross-file inheritance (`engine.py:277`), so no root inherits, Task 8 mints a fresh root with an empty frontier, and `breakrule.resolve` reports `(True, 0.0)` on prose the author already rewrote past the break.

**Files:**
- Modify: `scripts/attribution/engine.py` — `_publish`, `_replay` loop order, the candidate type
- Modify: `scripts/attribution/lineage.py` — accept carried lineage in `observe`
- Test: `scripts/tests/attribution/test_descent_integration.py`

**Interfaces:**
- Consumes: everything from Phase 3.
- Produces: published candidates carry `(roots, frontiers, descendants, ancestry)` from their source sentence.

- [ ] **Step 1: Write the failing engine-driven tests**

The existing `test_a_break_survives_every_later_revision` is pure frontier arithmetic — it constructs `DescentSignals` directly and never drives the engine, so it cannot see this. Add real ones:

```python
def test_a_break_survives_a_cross_file_move(tmp_path, capsys):
    """Prose rewritten past the break stays broken when moved to a new file."""
    ledger = _ledger(tmp_path)
    ledger.snapshot("a.md", _AGENT_PARAGRAPH, agent="claude")
    ledger.snapshot("a.md", _REWRITTEN_PARAGRAPH, agent="human")
    ledger.snapshot("b.md", _REWRITTEN_PARAGRAPH, agent="human")
    ledger.snapshot("a.md", "", agent="human")
    result = OriginEngine(_config(tmp_path)).analyze()
    moved = [l for l in result.lineages if l.path == "b.md"]
    assert moved, "the moved prose must keep a lineage record"
    assert all(is_broken(f, _THRESHOLDS) for f in moved[0].frontiers)


def test_a_break_survives_delete_and_reintroduce(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.snapshot("a.md", _AGENT_PARAGRAPH, agent="claude")
    ledger.snapshot("a.md", _REWRITTEN_PARAGRAPH, agent="human")
    ledger.snapshot("a.md", "placeholder.\n", agent="human")
    ledger.snapshot("a.md", _REWRITTEN_PARAGRAPH, agent="human")
    result = OriginEngine(_config(tmp_path)).analyze()
    (lineage,) = [l for l in result.lineages if l.path == "a.md"]
    assert all(is_broken(f, _THRESHOLDS) for f in lineage.frontiers)
```

Define `_AGENT_PARAGRAPH` and `_REWRITTEN_PARAGRAPH` as module constants: a paragraph of at least 20 content words, and a genuine reword of it sharing no content words, so the break is unambiguous under `_THRESHOLDS`.

- [ ] **Step 2: Run and confirm failure**

Run: `uv run pytest tests/attribution/test_descent_integration.py -k "cross_file_move or delete_and_reintroduce" -v`
Expected: FAIL — the moved copy reports a fresh root with an empty frontier.

- [ ] **Step 3: Reorder `observe` before `_publish`**

In `_replay`, swap the two calls (currently `_publish` at line 189, `tracker.observe` at 191) so a file's lineage exists before its units are published. `observe` touches no index, so this is safe.

- [ ] **Step 4: Carry lineage on published candidates**

Extend the candidate record `_publish` appends with the source sentence's `(roots, frontiers, descendants, ancestry)`, read from the tracker's state for that path and sentence index. Add a `LineageTracker.state_for(path, sentence_index)` accessor rather than reaching into `_state` from the engine.

- [ ] **Step 5: Inherit carried lineage in `observe`**

When `_parents` yields nothing but the unit matched an exact candidate carrying lineage, adopt that candidate's roots, frontiers, descendants and ancestry instead of minting. Descendant indices must be **remapped** to this file's token indices — the candidate's indices belong to the source file. Map by position within the unit's prose indices.

- [ ] **Step 6: Run the tests, then the suite**

Run: `uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/`
Expected: all pass, **including `test_audit_exit_codes_and_shape_are_unchanged_by_phase_three` unmodified.** This task edits functions that also assign origins; if the audit test moves, revert and separate the diffs.

- [ ] **Step 7: Add the same-event ordering test**

Spec §12 flags that the reorder changes what is visible within one commit. Pin the new behaviour:

```python
def test_a_same_event_copy_inherits_the_sources_lineage(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.snapshot("a.md", _AGENT_PARAGRAPH, agent="claude")
    ledger.snapshot_many(
        {"a.md": _AGENT_PARAGRAPH, "c.md": _AGENT_PARAGRAPH}, agent="human"
    )
    result = OriginEngine(_config(tmp_path)).analyze()
    copied = [l for l in result.lineages if l.path == "c.md"]
    assert copied and copied[0].roots[0].commit != result.ledger_tip
```

If the ledger helper has no `snapshot_many`, write the two files and commit once using the same mechanism `test_integration.py` uses for multi-file events.

- [ ] **Step 8: Commit**

```bash
git add scripts/attribution/engine.py scripts/attribution/lineage.py scripts/tests/attribution/
git commit -m "feat(attribution): carry lineage through copies so breaks survive moves"
```

---

## Phase 5 — Reports

### Task 11: Report honesty — D4 residual, D6, D3 test inversion, `TaintRoot` contract

**Files:**
- Modify: `scripts/attribution/reports.py`, `scripts/attribution/models.py`
- Test: `scripts/tests/attribution/test_reports.py`, `test_descent_integration.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_lineage_text_renders_an_empty_frontier_as_na(capsys):
    """A freshly minted root has measured nothing; 0.000 would read as 'almost gone'."""
    _render_lineage(_lineage_with_empty_frontier())
    assert "n/a" in capsys.readouterr().out
    assert "0.000" not in capsys.readouterr().out


def test_agent_report_max_signal_column_is_na_for_empty_frontiers():
    report = agent_report(_result_with_empty_frontier(), by="paragraph")
    assert report.rows[0]["max_signal"] == "n/a"


def test_an_agent_copy_of_indexed_prose_mints_a_taint_root(tmp_path):
    """Inverted from the Phase 3 defect pin: copied agent prose is now tracked."""
    ledger = _ledger(tmp_path)
    ledger.snapshot("a.md", _AGENT_PARAGRAPH, agent="claude")
    ledger.snapshot("export.md", _AGENT_PARAGRAPH, agent="human")
    result = OriginEngine(_config(tmp_path)).analyze()
    assert [l for l in result.lineages if l.path == "export.md"]
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution -k "empty_frontier or mints_a_taint_root" -v`

- [ ] **Step 3: Render `n/a` for empty frontiers** in `attr lineage` text output and `agent_report`'s `max_signal` column. JSON and JSONL keep full float fidelity — format at the render layer only.

- [ ] **Step 4: Delete the xfail** on the old D3 test from Task 8 and remove the superseded test, replaced by the inverted one above.

- [ ] **Step 5: Fix the `TaintRoot` docstring.** It currently says "a sentence's state immediately after the agent snapshot that tainted it". Replace with the origin-group contract: the root names an `(agent, commit)` origin group's tokens, and `commit` may name a commit at which this path did not yet exist. Update `reports.lineage`'s missing-record prose in the same commit.

- [ ] **Step 6: Report D6 honestly.** Where `worklist` prints its tier legend, state that the `descended` tier requires a sentence with no agent and no unknown token, which on a corpus that is 96% unknown is nearly unreachable by construction — verbatim-retyped machine prose exact-rematches and lands in tier 1 instead.

- [ ] **Step 6a: Gate `_unit_rows` through `_included()` (ruled during execution — Task 3 fallout)**

`reports._unit_rows` (~`reports.py:1001-1071`) backs `agent_report`, whose default is
`by="paragraph"` (~`:1078`). It computes `agent_tokens`/`unknown_tokens` at ~`:1020-1021` over
`tokens = file.tokens[unit.start_token : unit.end_token]` (~`:1017`) with **no** submitted-bucket
filter — unlike `audit()` and `worklist()`, which gate every token through `_included()`
(`reports.py:52-53`, used at ~`:319`, `:554`, `:570`, `:587`).

Task 3 made this live: `tokenizer._merge_prose_free_ranges` folds a standalone apparatus-only
paragraph (a fenced draftnote) into the adjacent prose paragraph's span, so that paragraph's
`end_token` now reaches into the draftnote. Unfiltered, an LLM-authored token inside the folded-in
draftnote is counted as the paragraph's own `agent_tokens`, and the paragraph reports
tainted/mixed — the same false positive that was fixed for sentences, still live one level up, in
the **default** report mode. Before Task 3 a draftnote was its own paragraph, so this did not arise.

Gate the count through `_included()` the way `audit()` and `worklist()` do. Add a test with a
mixed-bucket paragraph — a body paragraph adjacent to an LLM-authored fenced draftnote — asserting
the paragraph's `agent_tokens` excludes the draftnote's tokens. No existing test covers this:
`test_agent_report_default_by_paragraph_combines_multi_sentence_descent` uses two pure-`body`
sentences with no apparatus.

`viewer._paragraphs` (~`viewer.py:267-279`) does NOT share the defect — it rolls up already-computed
`_sentence_views` rather than re-scanning the raw span — so the sentence-level fix already protects
it transitively. Do not "fix" the viewer.

- [ ] **Step 7: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/reports.py scripts/attribution/models.py scripts/tests/attribution/
git commit -m "fix(attribution): report descent honestly after the root change"
```

### Task 12: Hull spans in `attr lineage` and worklist JSON

The actionable datum is *which clause* still carries machine wording. Nothing currently exposes it.

**Files:**
- Modify: `scripts/attribution/reports.py` — `WorkItem` gains `hull_start`, `hull_end`
- Modify: `scripts/attribution/cli.py` — `attr lineage` output
- Test: `scripts/tests/attribution/test_reports.py`, `test_cli.py`

- [ ] **Step 1: Write the failing test**

```python
def test_work_items_carry_the_hull_span():
    """The hull locates the surviving machine wording inside the sentence."""
    report = worklist(_result_with_partial_descent(), thresholds=_THRESHOLDS)
    item = report.items[0]
    assert item.hull_start is not None
    assert item.hull_start >= item.start
    assert item.hull_end <= item.end
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_reports.py -k hull_span -v`

- [ ] **Step 3: Compute hull character offsets** from the descendants' `Token.start`/`end` extrema, add `hull_start: int | None` and `hull_end: int | None` to `WorkItem` and its `to_dict`, and print them in `attr lineage`'s text output alongside the root.

- [ ] **Step 4: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/reports.py scripts/attribution/cli.py scripts/tests/attribution/
git commit -m "feat(attribution): expose the hull span that locates surviving wording"
```

### Task 13: Hull highlighting in the viewer, and `worklist --broken`

**Files:**
- Modify: `scripts/attribution/viewer.py`, `scripts/attribution/templates/view.html.j2`
- Modify: `scripts/attribution/reports.py`, `scripts/attribution/cli.py`
- Test: `scripts/tests/attribution/test_viewer.py`, `test_reports.py`, `test_cli.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_the_viewer_highlights_the_hull(tmp_path):
    html = render_view(_result_with_partial_descent(), thresholds=_THRESHOLDS)
    assert 'class="hull"' in html


def test_worklist_broken_lists_rewritten_spans():
    """A break is a falsifiable claim; broken spans are where style residue hides."""
    report = worklist(_result_with_a_break(), thresholds=_THRESHOLDS, broken=True)
    assert report.items
    assert all(item.status == "broken" for item in report.items)


def test_worklist_broken_is_empty_without_breaks():
    report = worklist(_result_with_live_descent(), thresholds=_THRESHOLDS, broken=True)
    assert report.items == ()
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution -k "highlights_the_hull or worklist_broken" -v`

- [ ] **Step 3: Add hull highlighting.** Emit the hull offsets into the embedded JSON and wrap those characters in `<span class="hull">`, with a legend row. Keep the existing token-origin colouring untouched — that is Layer 1 and must not be conflated with Layer 2.

- [ ] **Step 4: Add `worklist --broken`.** Broken roots survive in `SentenceLineage.roots` (`breakrule.resolve` skips them but `lineage.result()` keeps them), so select sentences whose every root is broken, label them `broken`, and print an advisory line: `rewritten -- style check advised (see style_arbiter.py)`.

**Strictly one-directional.** Do not import style verdicts into attribution output. A style pass is a text judgement and must never read as provenance clearance.

- [ ] **Step 5: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/viewer.py scripts/attribution/templates/view.html.j2 scripts/attribution/reports.py scripts/attribution/cli.py scripts/tests/attribution/
git commit -m "feat(attribution): highlight hulls and list broken spans for style review"
```

---

## Phase 6 — New surfaces

### Task 14: `attr runs` — contiguous agent runs (Layer 1)

**Files:**
- Create: `scripts/attribution/runs.py`
- Modify: `scripts/attribution/cli.py`
- Test: `scripts/tests/attribution/test_runs.py`

**Interfaces:**
- Produces: `runs.agent_runs(result, min_tokens=0) -> tuple[AgentRun, ...]` where `AgentRun` carries `path`, `start`, `end`, `token_count`, `origin_agent`, `origin_commit`, `origin_path`.

- [ ] **Step 1: Write the failing tests**

```python
def test_runs_group_consecutive_tokens_of_one_origin():
    runs = agent_runs(_result_with_agent_span())
    assert len(runs) == 1
    assert runs[0].token_count == 6


def test_runs_cross_sentence_boundaries():
    """A run is a token-layer fact; sentence edges do not break it."""
    runs = agent_runs(_result_with_agent_span_across_two_sentences())
    assert len(runs) == 1


def test_runs_carry_ledger_pointers_not_norms():
    """Watermark tests need surface bytes; norms are casefolded and stripped."""
    run = agent_runs(_result_with_agent_span())[0]
    assert run.origin_commit and run.origin_path
    assert not hasattr(run, "norms")
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_runs.py -v`

- [ ] **Step 3: Implement `runs.py`.** Walk `file.tokens`, grouping consecutive tokens whose `origin.agent` is a known agent and whose `(origin.agent, origin.commit, origin.path)` matches the run in progress. Emit character `start`/`end` from `Token.start`/`end`. No thresholds in this module — `min_tokens` is a caller-supplied filter for display only, defaulting to 0.

- [ ] **Step 4: Wire `attr runs`** into `cli.py` with `--json`, and a header stating: detection of watermarks requires the provider's key, needs a run of tens of tokens, degrades under interleaved revision, and **absence of a watermark is never evidence of human authorship.**

- [ ] **Step 5: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/runs.py scripts/attribution/cli.py scripts/tests/attribution/test_runs.py
git commit -m "feat(attribution): add attr runs -- contiguous agent runs with ledger pointers"
```

### Task 15: `attr disclose` — the disclosure statement (Layer 3)

**Files:**
- Create: `scripts/attribution/disclose.py`
- Modify: `scripts/attribution/cli.py`
- Test: `scripts/tests/attribution/test_disclose.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_disclosure_states_the_paste_gap():
    """The claim is bounded by what capture can see; say so, or it overstates."""
    text = disclose(_result_with_agent_tokens())
    assert "hooked agent" in text
    assert "pasted" in text.lower()


def test_disclosure_states_the_ideation_boundary():
    text = disclose(_result_with_agent_tokens())
    assert "ideation" in text.lower() or "conversation" in text.lower()


def test_disclosure_gate_is_not_open_descent():
    """_is_open_descent is nearly dead on a 96%-unknown corpus."""
    text = disclose(_result_with_only_broken_roots())
    assert "broken" in text.lower()


def test_disclosure_is_empty_for_a_file_with_no_story():
    assert disclose(_result_with_no_agent_tokens()) == ""
```

- [ ] **Step 2: Run and confirm failure.** Run: `uv run pytest tests/attribution/test_disclose.py -v`

- [ ] **Step 3: Implement `disclose.py`.** Assemble from existing `AnalysisResult` data: agent sessions and commits (`CommitInfo`), token totals, live hulls, broken spans, capture gaps (`CaptureCaveat`). Gate on "anything with a story to disclose" — any agent token, any live root, or any broken root — **not** `_is_open_descent`.

The statement must include both limits verbatim in substance:

> This system tracks machine text that entered through a hooked agent. Text pasted from a chat window is recorded as human-authored and is not covered. Ideation in conversation — an outline or line of argument typed out by the author — is out of scope by design.

- [ ] **Step 4: Wire `attr disclose`** into `cli.py`, per-file and per-project, with `--json`.

- [ ] **Step 5: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/attribution/disclose.py scripts/attribution/cli.py scripts/tests/attribution/test_disclose.py
git commit -m "feat(attribution): add attr disclose with its stated limits"
```

---

## Phase 7 — Rollout

### Task 16: Property tests for the new invariants

**Files:**
- Modify: `scripts/tests/attribution/test_descent_integration.py`

- [ ] **Step 1: Add the property tests**

```python
@given(history=_history, thresholds=_thresholds)
def test_survival_never_exceeds_one(history, thresholds):
    """Survival is content descendants over content root size, both bounded."""
    for signals in _fold(history):
        assert 0.0 <= signals.survival <= 1.0


def test_signals_are_independent(tmp_path):
    """Insertions among surviving agent tokens lower editSim while survival holds.

    This is the property the contiguous hull exists to preserve; if the hull is
    ever 'simplified' back to the bare descendant subsequence, editSim collapses
    into survival and the three-signal break rule silently becomes one signal.
    """
    ledger = _ledger(tmp_path)
    ledger.snapshot("a.md", _AGENT_PARAGRAPH, agent="claude")
    ledger.snapshot("a.md", _AGENT_PARAGRAPH_WITH_INSERTIONS, agent="human")
    result = OriginEngine(_config(tmp_path)).analyze()
    (lineage,) = result.lineages
    latest = lineage.frontiers[0][-1]
    assert latest.survival > 0.8
    assert latest.edit_similarity < latest.survival


def test_duplicate_sentences_in_one_file_keep_their_lineage(tmp_path):
    """Pinned pre-existing fragility: _consume_previous_unit can consume the
    single previous unit for one copy and return None for the other."""
    ledger = _ledger(tmp_path)
    ledger.snapshot("a.md", _AGENT_PARAGRAPH, agent="claude")
    ledger.snapshot("a.md", _AGENT_PARAGRAPH + "\n\n" + _AGENT_PARAGRAPH, agent="human")
    result = OriginEngine(_config(tmp_path)).analyze()
    assert len([l for l in result.lineages if l.path == "a.md"]) == 2
```

`_AGENT_PARAGRAPH_WITH_INSERTIONS` is `_AGENT_PARAGRAPH` with human clauses interleaved between its sentences, keeping every original content word.

If `test_duplicate_sentences_in_one_file_keep_their_lineage` fails, that is the spec §12 known fragility surfacing. Do not fix it in this task — mark it `xfail(strict=True)` with a comment pointing at spec §12, and report it.

- [ ] **Step 2: Run and commit**

```bash
uv run pytest tests/attribution -q && uv run ruff check attribution/ tests/attribution/
git add scripts/tests/attribution/test_descent_integration.py
git commit -m "test(attribution): pin the independence of the three signals"
```

### Task 17: Version bump, parent-spec amendment, and verification

**Files:**
- Modify: `scripts/attribution/store.py` — `ENGINE_VERSION`
- Modify: `docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md` — §6.3
- Modify: `scripts/attribution/store.py` — `_hashed_sources()`

- [ ] **Step 1: Bump `ENGINE_VERSION` to `origin-v4`.**

- [ ] **Step 2: Confirm `_hashed_sources()` covers every changed decision module** — `tokenizer.py`, `engine.py`, `lineage.py`, `descent.py` — and that `breakrule.py` is still **absent**, so a threshold retune costs nothing.

- [ ] **Step 3: Strike the optional fourth signal from the parent spec §6.3**, recording the rationale: it measures idea-descent, which is out of scope per the author's standard. Do not delete §6.3's other content.

- [ ] **Step 4: Verify INV-2 by construction**

```bash
git diff e295b9e..HEAD -- scripts/attribution/reports.py | grep -c "def audit"
uv run pytest tests/attribution/test_descent_integration.py::test_audit_exit_codes_and_shape_are_unchanged_by_phase_three -v
```

Expected: the audit test passes and its source is unmodified since `e295b9e`.

- [ ] **Step 5: Full verification**

```bash
uv run pytest tests/attribution -q
uv run pytest -q                       # whole suite; 1 pre-existing unrelated failure
uv run ruff check attribution/ tests/attribution/
```

- [ ] **Step 6: Re-run the POC against a fresh replica**

Rebuild the replica per Part B of the Task 8 brief in `docs/superpowers/sdd-checkpoint/2026-08-18-palimpsest-phase3-descent-overlay/`, then confirm against POC §5: the zero-survivor still-descended class (18 records) is gone, and record the new distribution of root share. Write the findings to `docs/superpowers/handoffs/2026-08-19-palimpsest-wording-descent-poc.md`.

- [ ] **Step 7: Derive `root_min_tokens` from the corpus.** The default of 4 is a starting value. Using the replica, report how the flagged-set size responds to 2/3/4/6/8 and recommend one. Do not silently keep 4 if the data says otherwise.

- [ ] **Step 8: Commit**

```bash
git add scripts/attribution/store.py docs/superpowers/
git commit -m "chore(attribution): bump to origin-v4 and record the POC re-run"
```

---

## Merge

Use `superpowers:finishing-a-development-branch`. Before merging, re-check that `master` still merges cleanly (it gains ReSem commits continuously), and delete the stale untracked copy of `docs/superpowers/handoffs/2026-08-18-palimpsest-phase3-poc.md` from the live vault first — it differs from the branch version and will block the merge.

The vault rebuilds **once**, at this merge, because `palimpsest-phase3` and this branch land together.
