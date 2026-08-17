# Palimpsest Global Origin Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Derive deterministic token provenance from the shadow ledger, warn on unknown baseline prose, fail audits only for known-agent tokens, and preserve provenance when substantial text is copied between covered files.

**Architecture:** Replay ledger commits in order into a Markdown-aware token graph. Each commit is processed against a frozen index of strictly earlier commits: exact paragraph/sentence hashes inherit whole provenance vectors, local diffs retain surviving tokens, and a global rolling-span matcher reattaches copied sequences of at least 12 lexical tokens. Persist the derived current state and history in SQLite; reporting commands consume the same engine result and never infer provenance themselves.

**Tech Stack:** Python 3.14, stdlib (`dataclasses`, `difflib`, `hashlib`, `json`, `re`, `sqlite3`, `subprocess`), existing `draftdown.py`, shadow Git ledger, pytest, Rich for terminal presentation.

**Spec:** `docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md` (§§2, 5, 7, 8, 9 Phase 2)

## Global Constraints

- Provenance states are `unknown`, `human`, or a configured named agent; `unknown` is never treated as human or AI.
- The baseline commit's complete token vector is `unknown` regardless of content similarity elsewhere.
- Global matching consults only commits strictly earlier than the current commit; files changed together cannot attribute one another.
- Exact normalized paragraph and sentence matches have priority over local diff and partial-span matching.
- Partial global inheritance requires at least `matching.copy_min_tokens = 12` lexical tokens in one contiguous normalized token sequence.
- Candidate histories that disagree on any matched token's provenance state resolve that destination token to `unknown`.
- Unmatched tokens receive the current snapshot's `Attribution-Agent` value.
- Markdown reflow does not change token identity; source code-point offsets and line numbers remain reportable.
- Every prose bucket is analyzed. `--submitted-only` means body plus proper-footnote tokens; default reports all buckets.
- `attr audit` exits 1 only for surviving known-agent tokens, exits 0 for human/unknown-only content, and prints a prominent unknown/inconclusive warning when unknown tokens survive.
- `attr worklist` includes known-agent and unknown spans; known-agent spans rank first.
- Cache deletion and rebuild must yield byte-for-byte equivalent JSON output for the same ledger tip, engine version, tokenizer hash, and config.
- Phase 3 semantic descent/break signals are not computed here; the origin worklist schema includes nullable descent fields for the later overlay.

## File Structure

```text
scripts/attribution/
  models.py          # immutable token, origin, snapshot, and report records
  tokenizer.py       # DraftDown-aware buckets, tokens, paragraphs, sentences
  ledger_reader.py   # ordered commit metadata and changed-file snapshots
  store.py           # SQLite schema, deterministic persistence, cache key
  engine.py          # replay, exact matching, local token diff
  span_match.py      # global rolling anchors, maximal extension, conflicts
  reports.py         # audit/worklist/blame/stats data and text/JSON rendering
  cli.py             # Phase-2 command parsing and exit codes
scripts/draftdown.py # public offset-preserving prose bucket spans
scripts/tests/attribution/
  test_tokenizer.py
  test_ledger_reader.py
  test_store.py
  test_engine.py
  test_span_match.py
  test_reports.py
  test_origin_integration.py
```

The tokenizer owns syntax; the engine never parses Markdown. The reader owns Git; the engine receives immutable revision events. The span matcher owns cross-file identity and has no filesystem access. Reports consume stored origins and cannot modify ledger or cache state.

---

### Task 1: Offset-Preserving DraftDown Tokenizer

**Files:**
- Modify: `scripts/draftdown.py`
- Create: `scripts/attribution/models.py`
- Create: `scripts/attribution/tokenizer.py`
- Create: `scripts/tests/attribution/test_tokenizer.py`
- Test: `scripts/tests/test_draftdown_pipeline.py`

**Interfaces:**
- Produces: `draftdown.ProseSpan(start: int, end: int, bucket: str)` and `classify_prose_spans(text: str) -> tuple[ProseSpan, ...]`; `Token(text, norm, start, end, line, bucket, lexical)`; `Unit(kind, start_token, end_token, norm_hash)`; `TokenizedDocument(text, tokens, sentences, paragraphs)`; `SourceRef(agent, commit, path, token_index)`; `OriginRef(agent, commit, path, token_index, candidates: tuple[SourceRef, ...] = ())`; `AttributedToken(token, origin)`; `AnalyzedFile(path, commit, tokens, sentences, paragraphs)`; `CommitInfo(commit, authored_at, agent, capture)`; `CaptureCaveat(commit, capture, agent, paths)`; `AnalysisResult(ledger_tip, files, commits, caveats)` with canonical `to_dict()`/`to_json()`; type alias `TokenSequence = tuple[AttributedToken, ...]`; `tokenize(text: str) -> TokenizedDocument`.

- [ ] **Step 1: Write failing bucket-span tests**

Use one hand-checked document containing frontmatter, body, proper footnote, inline footnote, fenced draftnote, fenced keepnote, inline draftnote, code, math, HTML comment, and URL. Assert every lexical token belongs to exactly one literal bucket and offsets slice back to the original token:

````python
def test_tokenizer_assigns_disjoint_draftdown_buckets():
    text = """---
title: Apparatus
---
Body *word* with ^[inline note] and [link](https://example.test).

[^n]: proper footnote

```draftnote
draft words
```
```keepnote
keep words
```
`? margin words` and `code` $math$ <!-- hidden -->
"""
    doc = tokenize(text)
    actual = [(token.text, token.bucket) for token in doc.tokens if token.lexical]
    assert actual == [
        ("title", "apparatus"), ("Apparatus", "apparatus"),
        ("Body", "body"), ("word", "body"), ("with", "body"),
        ("inline", "inline_footnote"), ("note", "inline_footnote"),
        ("and", "body"), ("link", "body"),
        ("https", "apparatus"), ("example", "apparatus"),
        ("test", "apparatus"), ("proper", "proper_footnote"),
        ("footnote", "proper_footnote"), ("draft", "draftnote"),
        ("words", "draftnote"), ("keep", "keepnote"),
        ("words", "keepnote"), ("margin", "draftnote"),
        ("words", "draftnote"), ("code", "apparatus"),
        ("math", "apparatus"), ("hidden", "apparatus"),
    ]
    assert all(text[token.start:token.end] == token.text for token in doc.tokens)
````

- [ ] **Step 2: Run tokenizer test to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_tokenizer.py -q`

Expected: import failure for absent tokenizer/models APIs.

- [ ] **Step 3: Add public DraftDown span classification**

Implement a character-bucket array initialized to `body`. Mark frontmatter and non-prose syntax `apparatus`; reuse the existing balanced inline-note scanner and fenced/reference-footnote regexes to mark note bodies with their bucket while their delimiters remain apparatus. Apply regions from broadest to most specific so note bodies overwrite body but code/math inside a note become apparatus. Collapse adjacent equal buckets into immutable `ProseSpan` records. Existing word-count functions remain unchanged.

- [ ] **Step 4: Tokenize with stable offsets and normalized units**

Use DraftDown's `_WORD_RE` plus punctuation/Markdown functional characters as tokens. Set `norm = text.casefold()` for lexical tokens, preserve punctuation literally, and exclude whitespace. `line = text.count("\n", 0, start) + 1`. Split paragraphs at blank lines within a bucket and sentences at `.?!` or block boundaries with the spec's abbreviation guards. Hash `"\x1f".join(token.norm...)` using BLAKE2b digest size 16.

- [ ] **Step 5: Add reflow and unit tests**

Assert `A sentence wraps\nhere.` and `A sentence wraps here.` produce identical sentence hashes, while offsets/lines reflect their own source. Assert `e.g.`, `cf.`, `p.`, `ff.`, and `417a20` do not end sentences. Assert `@citation`, `[^note]`, and `[[wiki link]]` tokenize as units.

- [ ] **Step 6: Verify and commit tokenizer**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_tokenizer.py tests/test_draftdown_pipeline.py tests/test_wordcount_toc.py -q`

Run: `cd scripts && uv run ruff check draftdown.py attribution/models.py attribution/tokenizer.py tests/attribution/test_tokenizer.py`

Expected: all pass and lint is clean.

```bash
git add scripts/draftdown.py scripts/attribution/models.py scripts/attribution/tokenizer.py scripts/tests/attribution/test_tokenizer.py
git commit -m "feat: tokenize DraftDown provenance spans"
```

---

### Task 2: Deterministic Ledger Revision Reader

**Files:**
- Create: `scripts/attribution/ledger_reader.py`
- Create: `scripts/tests/attribution/test_ledger_reader.py`

**Interfaces:**
- Consumes: `.attribution/ledger.git` and structured commit trailers.
- Produces: `FileSnapshot(path: str, previous_path: str | None, content: str | None)`; `RevisionEvent(commit, parent, authored_at, agent, capture, session, files)`; `LedgerReader(ledger: Ledger).events() -> tuple[RevisionEvent, ...]`.

- [ ] **Step 1: Write a real-ledger revision fixture**

Create an unknown baseline with two files, then commit a Claude edit, a human rename, a human deletion, and a multi-file catch-up. Assert literal ordered events, including `previous_path` for rename, `content=None` for deletion, sorted paths within the multi-file event, and exact agent/capture trailers.

- [ ] **Step 2: Run the reader test to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_ledger_reader.py -q`

Expected: import failure for `attribution.ledger_reader`.

- [ ] **Step 3: Implement Git replay**

Use `git rev-list --reverse --parents main` for commit order. For each commit, read metadata with NUL-delimited `%H`, `%P`, `%aI`, `%an <%ae>`, and `%B`; parse trailers with `git interpret-trailers --parse`. Use `git diff-tree --root --no-commit-id --name-status -r -M <commit>` for changed paths. Read content with `git show <commit>:<path>`; decode UTF-8 strictly so corrupt/non-Markdown input fails visibly. Filter every destination path through `Config.in_scope`, retain an in-scope rename source as `previous_path`, and never enumerate the main repo.

- [ ] **Step 4: Add malformed-metadata tests**

Create a content commit without `Attribution-Agent`; assert `LedgerFormatError` names its SHA. Create a baseline trailer with agent human; assert `LedgerFormatError("baseline must be unknown")`. An empty administrative init commit is the only event omitted.

- [ ] **Step 5: Verify and commit reader**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_ledger_reader.py -q`

Run: `cd scripts && uv run ruff check attribution/ledger_reader.py tests/attribution/test_ledger_reader.py`

```bash
git add scripts/attribution/ledger_reader.py scripts/tests/attribution/test_ledger_reader.py
git commit -m "feat: replay attribution ledger revisions"
```

---

### Task 3: SQLite Graph Store and Cache Identity

**Files:**
- Create: `scripts/attribution/store.py`
- Create: `scripts/tests/attribution/test_store.py`

**Interfaces:**
- Consumes: model records from Task 1.
- Produces: `CacheKey(ledger_tip, engine_version, tokenizer_hash, config_hash)`; `GraphStore(path: Path)` context manager; `replace(key: CacheKey, result: AnalysisResult) -> None`, `load(key: CacheKey) -> AnalysisResult | None`, and `clear() -> None`.

- [ ] **Step 1: Write round-trip and invalidation tests**

Persist a file containing human, Claude, and unknown tokens with offsets and origin refs. Close/reopen SQLite and assert `result.to_json()` is byte-identical. Change each cache-key field independently and assert `load` returns `None`. Assert `clear` removes rows but not `.attribution/config.toml` or the ledger.

- [ ] **Step 2: Run store tests to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_store.py -q`

Expected: import failure for `attribution.store`.

- [ ] **Step 3: Implement normalized schema and deterministic reads**

Create tables `cache_meta`, `commits`, `caveats`, `files`, `snapshots`, `tokens`, and `units` with foreign keys enabled. Tokens store current file/path position plus `origin_agent`, `origin_commit`, `origin_path`, `origin_token`, and bucket. Insert in commit order and sorted file/token sequence inside one transaction; load with explicit `ORDER BY` clauses. Serialize optional source candidates and caveat paths as sorted compact JSON.

- [ ] **Step 4: Compute stable cache keys**

Set `ENGINE_VERSION = "origin-v1"`. Hash the bytes of `draftdown.py` and `tokenizer.py` in sorted path order. Hash a canonical JSON object containing scope paths, exclusions, `include_ignored`, agents, and matching config. The ledger tip comes from `Ledger.tip()`.

- [ ] **Step 5: Verify and commit store**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_store.py -q`

Run: `cd scripts && uv run ruff check attribution/store.py tests/attribution/test_store.py`

```bash
git add scripts/attribution/store.py scripts/tests/attribution/test_store.py
git commit -m "feat: persist deterministic attribution graph"
```

---

### Task 4: Exact Global Origin Replay and Local Diff

**Files:**
- Create: `scripts/attribution/engine.py`
- Create: `scripts/tests/attribution/test_engine.py`

**Interfaces:**
- Consumes: `LedgerReader.events()`, `tokenize`, and `GraphStore`.
- Produces: `OriginEngine(cfg, ledger, store).analyze(force: bool = False) -> AnalysisResult`; exact global unit index keyed by `(kind, norm_hash)`.

- [ ] **Step 1: Write baseline and local-edit tests**

Assert every token in a baseline file is unknown. In a later human snapshot, unchanged tokens retain unknown while inserted tokens are human. In a Claude snapshot, newly inserted tokens are Claude. Reflow and an intra-file paragraph move preserve every origin ref.

- [ ] **Step 2: Run engine test to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_engine.py -q`

Expected: import failure for `attribution.engine`.

- [ ] **Step 3: Implement commit-frozen replay**

For each revision event, copy the exact-unit indexes from all earlier commits as read-only inputs. Process changed files in sorted path order but do not publish their new units until every file in that event has finished. Apply renames before tokenization. Deletions remove current state but retain historical indexes.

Record a `CaptureCaveat` for every `catchup` event and every Codex event captured as `watcher` (marker mode), with its sorted affected paths. These are reporting facts and never alter token origin.

- [ ] **Step 4: Implement exact-unit inheritance**

For each new paragraph, then each remaining sentence, look up normalized hash candidates. Require identical normalized token sequences, not hash equality alone. If all candidate provenance-state vectors agree, inherit token origins; when vectors disagree, emit unknown origins with sorted candidate refs. Baseline events bypass matching and assign unknown directly.

- [ ] **Step 5: Implement local diff fallback**

Run `difflib.SequenceMatcher(autojunk=False)` on remaining current and previous same-file normalized tokens. Equal opcodes inherit origins; insert/replace tokens remain unassigned. Assign all still-unassigned tokens to the current event's agent. Preserve origin refs through deletion and later exact reintroduction.

- [ ] **Step 6: Add cross-file exact and same-commit tests**

Assert a Claude paragraph copied later into another file remains Claude; a mixed-origin paragraph copies its token vector; two identical files first appearing in one human commit remain independently human rather than attributing one another; and two prior identical paragraphs with human versus Claude provenance make the later destination unknown.

- [ ] **Step 7: Verify and commit exact engine**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_engine.py -q`

Run: `cd scripts && uv run ruff check attribution/engine.py tests/attribution/test_engine.py`

```bash
git add scripts/attribution/engine.py scripts/tests/attribution/test_engine.py
git commit -m "feat: derive global exact token origins"
```

---

### Task 5: Conservative Cross-File Phrase Inheritance

**Files:**
- Create: `scripts/attribution/span_match.py`
- Create: `scripts/tests/attribution/test_span_match.py`
- Modify: `scripts/attribution/engine.py`
- Modify: `scripts/tests/attribution/test_engine.py`

**Interfaces:**
- Consumes: unmatched token runs and prior committed token sequences.
- Produces: `SpanIndex(min_lexical_tokens: int)`, `add(source: TokenSequence, commit_order: int) -> None`, and `matches(destination: TokenSequence) -> tuple[SpanMatch, ...]`; `SpanMatch(dest_start, dest_end, candidates)` sorted longest-first, then destination offset.

- [ ] **Step 1: Write threshold and maximal-match tests**

Index a 14-word Claude sequence. Assert an exact contiguous 12-word destination matches and inherits Claude, an 11-word destination does not match and stays current-human, and punctuation/whitespace normalization does not prevent a match. Assert the matcher extends a 12-token anchor to the maximal equal span and returns non-overlapping matches deterministically.

- [ ] **Step 2: Run span tests to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_span_match.py -q`

Expected: import failure for `attribution.span_match`.

- [ ] **Step 3: Implement rolling anchors and extension**

Build anchors over normalized non-whitespace token sequences but count only `token.lexical` toward the threshold. Hash each minimal window containing exactly 12 lexical tokens; store commit/path/start/end plus the complete normalized slice and origin vector. For a destination anchor hit, verify tokens directly, extend left/right while normalized tokens agree, then greedily accept candidates by descending span length without overlapping already accepted destination tokens.

- [ ] **Step 4: Implement conflict resolution**

Compare candidate `origin_agent` token by token after alignment. Equal agent states inherit the deterministically earliest `(commit_order, path, token_index)` origin ref. Any state disagreement becomes a new unknown origin carrying all sorted candidate refs. A prior unknown candidate conflicts with human or agent and therefore remains unknown.

- [ ] **Step 5: Integrate after exact units and local equals**

Run partial matching only on tokens still assigned to the current event by fallback. Replace their provisional origins when a global match exists; never overwrite exact-unit or local-equal inheritance. Publish matched current sequences to the index only after the whole revision event completes.

- [ ] **Step 6: Add cross-file phrase scenarios**

Test Claude→human-file copy, human→Claude-file copy, mixed vector copy, delete/reintroduce in another file, conflict→unknown, same-commit isolation, below-threshold current attribution, and deterministic rebuild equality.

- [ ] **Step 7: Verify and commit span matching**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_span_match.py tests/attribution/test_engine.py -q`

Run: `cd scripts && uv run ruff check attribution/span_match.py attribution/engine.py tests/attribution/test_span_match.py tests/attribution/test_engine.py`

```bash
git add scripts/attribution/span_match.py scripts/attribution/engine.py scripts/tests/attribution/test_span_match.py scripts/tests/attribution/test_engine.py
git commit -m "feat: inherit provenance across copied phrases"
```

---

### Task 6: Audit, Worklist, Blame, Stats, and CLI

**Files:**
- Create: `scripts/attribution/reports.py`
- Create: `scripts/tests/attribution/test_reports.py`
- Modify: `scripts/attribution/cli.py`
- Modify: `scripts/tests/attribution/test_cli.py`

**Interfaces:**
- Consumes: `AnalysisResult` from the engine/store.
- Produces: `audit(result, paths, submitted_only) -> AuditReport`; `worklist(...) -> WorklistReport`; `blame(...)`; `stats(...)`; compact `agent_report(...)`; CLI commands with `--json`.

- [ ] **Step 1: Write audit exit-semantics tests**

Use a result containing 5 human, 7 unknown, 3 Claude, and 2 Codex tokens. Assert audit exits 1 and lists each named agent. Remove known-agent tokens and assert exit 0 while text begins `WARNING: 7 unknown tokens; pre-baseline prose is inconclusive`. A human-only result exits 0 without warning. Assert `--submitted-only` excludes draftnote, keepnote, inline-footnote, and apparatus tokens but includes body and proper-footnote tokens.

- [ ] **Step 2: Write worklist grouping/ranking tests**

Assert adjacent flagged tokens in a sentence form one span with path, lines, bucket, counts, and origin refs. Known-agent/mixed spans precede unknown-only spans; ties sort by path then start offset. `--json` output uses stable key order and contains nullable `descent`/`max_signal` fields.

- [ ] **Step 3: Run report tests to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_reports.py -q`

Expected: import failure for `attribution.reports`.

- [ ] **Step 4: Implement report data and renderers**

Known agents are every configured key except `human` and `unknown`. Build reports from token records, never commit authors directly. Plain text is the source for exit behavior; JSON is canonical compact `json.dumps(..., sort_keys=True, ensure_ascii=False)`. Every audit prints the covered-path, hooked-agent, and post-baseline guarantee scope plus relevant catch-up/marker-mode caveats. Blame prints one line per sentence with the ordered set of origin states. Stats reports current surviving-token totals and shares per state, with zero-safe division; `--since` filters by the origin commit's position/date using `AnalysisResult.commits`. `agent_report` is the terse TSV/JSONL form of the same grouped units and never recomputes attribution.

- [ ] **Step 5: Extend CLI**

Add:

```text
attr audit [file | --all] [--submitted-only] [--json]
attr worklist [file | --all] [--submitted-only] [--json]
attr blame <file> [--json]
attr stats [--since <ledger-sha-or-ISO-date>] [--json]
attr report <file> [--by sentence|paragraph] [--only flagged] [--format tsv|jsonl]
```

Resolve paths through `Config.in_scope`; invalid/out-of-scope input exits 2. Construct `GraphStore(.attribution/cache/graph.sqlite)`, compute the cache key, and call `OriginEngine.analyze()`. Audit returns 1 only when `known_agent_tokens > 0`; all other successful report commands return 0.

- [ ] **Step 6: Verify CLI output and commit**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_reports.py tests/attribution/test_cli.py -q`

Run: `cd scripts && uv run ruff check attribution/reports.py attribution/cli.py tests/attribution/test_reports.py tests/attribution/test_cli.py`

```bash
git add scripts/attribution/reports.py scripts/attribution/cli.py scripts/tests/attribution/test_reports.py scripts/tests/attribution/test_cli.py
git commit -m "feat: report unknown and agent token origins"
```

---

### Task 7: End-to-End Replay, Determinism, and Live Read-Only Rollout

**Files:**
- Create: `scripts/tests/attribution/test_origin_integration.py`
- Modify: `docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md` only if implementation revealed an approved factual correction
- Derived state: `.attribution/cache/graph.sqlite` (ignored)

**Interfaces:**
- Consumes: Tasks 1–6 and the live unknown-baseline ledger.
- Produces: verified Phase-2 origin analysis without changing ledger or covered files.

- [ ] **Step 1: Write a complete synthetic story**

Build an unknown baseline, add a Claude paragraph, copy its full paragraph into another file as human, copy 12 tokens into a third file, create a conflicting human version, then copy the conflict into a fourth file. Assert: baseline unknown; full/partial copies Claude; conflicting destination unknown; audit exits 1 only for files retaining Claude; unknown-only audit exits 0 with warning; worklist orders Claude before unknown.

- [ ] **Step 2: Prove cache determinism**

Analyze once incrementally, save canonical JSON, delete only the temporary cache, analyze from scratch, and assert exact JSON equality. Reverse the insertion order of same-commit file snapshots in the fixture and assert identical output.

- [ ] **Step 3: Run focused and full verification**

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q`

Run: `cd scripts && uv run ruff check attribution tests/attribution`

Run: `cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests -q --tb=short`

Expected: attribution suite and lint pass. Record the full-suite result separately; do not alter unrelated template code for the already authorized wikilink/hash failure.

- [ ] **Step 4: Run live analysis read-only**

Record the live ledger tip and covered-file hashes. Run `scripts/attr stats --json`, `scripts/attr audit --all --json`, and `scripts/attr worklist --all --json`. Verify ledger tip and covered-file hashes are unchanged afterward. Expected initial result: substantial unknown baseline tokens, any known-agent tokens only from post-baseline agent captures, and audit exit determined solely by those known-agent tokens.

- [ ] **Step 5: Inspect representative cross-file results**

Use a synthetic committed ledger fixture for guaranteed copied phrases and inspect one live file only for sanity; do not claim that live matches exist unless the report proves them. Confirm every reported source commit/path exists in the ledger and every warning says pre-baseline provenance is inconclusive.

- [ ] **Step 6: Commit integration tests and factual documentation correction**

```bash
git add scripts/tests/attribution/test_origin_integration.py
git commit -m "test: verify global attribution origin workflow"
```

If an approved factual spec correction was required, stage that exact spec path in the same commit only when it describes implemented behavior; otherwise leave the spec untouched.
