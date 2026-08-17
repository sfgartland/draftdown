# Palimpsest — LLM Contribution Tracking for Tandem-Edited Drafts

**Status:** design spec, awaiting review
**Date:** 2026-08-17
**Working name:** _Palimpsest_ (a manuscript whose earlier writing shows through beneath the current text). CLI name: `attr`. Both provisional.

## 1. Problem and Requirements

The author tandem-edits paper drafts with LLM agents (Claude Code, Codex) in Helix, under a hard rule: **no LLM-generated text may remain in submitted writing.** Current practice (checkpoint commits before LLM sessions; git as the record) gives before/after diffs per session but no durable, queryable answer to "which spans of the current draft were introduced by an LLM, and which passages still descend from an LLM draft after my revisions?"

Requirements, as agreed:

- **R1 — Worklist.** For any draft, list the spans that still contain LLM-introduced text or descend from an LLM revision, ranked, so they can be rewritten.
- **R2 — Audit.** An audit-grade check: assert (and be able to demonstrate from a tamper-evident record) that a draft contains zero surviving LLM-introduced tokens. Full-rigor capture on covered paths.
- **R3 — Identity across revisions.** Attribution must survive text moving around the document, deletion-and-reintroduction, and incremental revision over many rounds. A revised passage remains identifiably "descended from an LLM version" until the descent identity **breaks** by an explicit, tunable rule.
- **R4 — No surface impositions.** No in-file markers, no CriticMarkup, no required formatting conventions (explicitly: no semantic line breaks). Files stay byte-for-byte as the author writes them.
- **R5 — Main repo untouched.** The vault's real git history stays curated and user-triggered (standing rule: no commits unless the user says so). All capture happens out of band.
- **R6 — Low token cost.** Attribution must not depend on agents self-reporting; capture is enforced by harness hooks and filesystem watching, costing zero prompt tokens.

### Non-goals and stated limitations

- **Mechanical provenance only.** The system records which _process_ caused bytes to change. It cannot detect derivation: reading an LLM suggestion and retyping it verbatim registers as human. That boundary remains personal discipline; the tool's audit claim is correspondingly worded ("no agent-typed token survives"), not "no idea originated with an LLM."
- **Not real-time collaboration.** Editing is strictly sequential (author or agent, never concurrently). No CRDT runtime; the CRDT literature contributes ideas (stable identity, span anchoring — Peritext), not machinery.
- **Not the whole vault.** Covered paths are an explicit allowlist (§4.1). Lecture notes keep the existing provenance-blockquote convention; `nmeta.py` / `process_handnotes.py` / `zllm.py` writes outside covered paths are unaffected.

## 2. Architecture Overview

Three layers. Lower layers are facts; upper layers are derived opinion.

```
CAPTURE   Claude Code hook ─┐
          Codex shim       ─┼─► snapshot events (file, content, author, time)
          Helix saves ──► watcher ─┘
                     │
LEDGER    shadow git repo (.attribution/ledger.git) — append-only,
          one commit per edit event, author-stamped. SINGLE SOURCE OF TRUTH.
                     │
ANALYSIS  WikiWho-style token-origin graph  (derived, rebuildable)
          + descent overlay with break rule (derived, rebuildable)
                     │
REPORTS   attr worklist · attr audit · attr lineage · attr blame · attr stats
```

**Invariant:** the analysis layer is a pure function of (ledger, engine version, config). Deleting `.attribution/cache/` and rebuilding yields bit-identical results. Author stamps are capture-time facts and can never be reconstructed after the fact; everything above the ledger can be recomputed retroactively under improved rules.

## 3. Ledger

A shadow git repository at `.attribution/ledger.git` with `core.worktree` set to the vault root. All operations use `git --git-dir=<vault>/.attribution/ledger.git --work-tree=<vault>`. It never touches the main repo's index, refs, or status. The main repo's `.gitignore` gains `.attribution/ledger.git/`, `.attribution/cache/`, and `.attribution/claims/` — state stays out of the main repo, while `.attribution/config.toml` and `.attribution/calibration/` are tracked (they are policy and judgment, not state).

- **One commit per edit event**, staged by pathspec restricted to covered paths (never `git add -A` unscoped).
- **Author encodes the actor:** `Severin <human@attribution>`, `Claude <claude@attribution>`, `Codex <codex@attribution>`. New agents are a config entry, not a schema change.
- **Commit message trailers** carry structured metadata:
  - `Attribution-Agent: human|claude|codex`
  - `Attribution-Capture: hook|watcher|catchup|manual`
  - `Attribution-Session: <session id>` when the capturing hook knows it
- **Renames** are detected by git; the engine follows them so token identity survives file moves/renames.
- `catchup` commits (§4.4) mark reduced-confidence windows; `attr audit` reports them.

Retention: append-only, never rewritten. Size is a non-issue at this corpus scale (git delta compression; the WikiWho paper's own materialization results support this).

## 4. Capture Layer

### 4.1 Scope config

`.attribution/config.toml` (tracked in the main repo — it is policy, not state):

```toml
[scope]
paths = [
  "projects/Research Paper/drafts/**/*.md",
  "projects/*/term-paper/**/*.md",
  "projects/*/final-paper/**/*.md",
  "projects/*/final-exam/**/*.md",
]

[agents]      # git author identities
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"

[thresholds]  # §6.3
surv  = 0.20
edit  = 0.50
vocab = 0.50
```

Initial globs cover the active paper projects; extending scope later is a config edit plus (optionally) a rebuild — attribution before the extension exists only at main-repo commit granularity, and reports say so for those files.

### 4.2 Agent capture — Claude Code (hook, exact)

Project `.claude/settings.json` gains a `PostToolUse` hook matching `Edit|Write|MultiEdit|NotebookEdit`, running `scripts/attribution/hook_snapshot.py`. The hook:

1. Reads the tool payload from stdin; extracts `file_path`. Exits silently if the path is out of scope.
2. Writes a **claim**: `.attribution/claims/<blake2-of-content>.json` containing path, content hash, agent name, timestamp, session id.
3. Commits the file to the ledger with the agent author and `Attribution-Capture: hook`.

Hooks travel with the harness config: whenever Claude Code runs in this project, capture is active. This is what makes the audit presumption safe (§4.5).

### 4.3 Agent capture — Codex (shim)

Codex CLI hook support varies by version; verify at implementation time. Two designs, in order of preference:

1. **Hooks, if the installed Codex supports post-edit hooks:** same script, same claims — exact attribution.
2. **Fallback — active-agent marker:** a wrapper (`codex-tracked`) touches `.attribution/agent-active-codex` for the lifetime of the Codex process. While the marker exists, the watcher attributes in-scope changes to Codex instead of human. Documented hazard: a human save into a covered path _during_ a Codex run would be misattributed; mitigated by the marker being per-run (not per-session) and by the author's actual workflow (no simultaneous editing). The audit report flags files whose history contains marker-mode Codex commits.

`zllm.py` and other in-repo scripts: if any ever writes to covered paths, instrument it directly with the same claim-plus-commit call (it is first-party code); until then, nothing to do.

### 4.4 Human capture — watcher

A Python daemon (`scripts/attribution/watcher.py`, `watchdog` library) run as a systemd user service:

- Watches covered paths; debounces 2 s of quiet per file.
- On a settled change: hash the content; if a claim with this hash exists and is fresh (≤ 60 s), the event is already captured by a hook — delete the claim, done. Otherwise commit as `human` with `Attribution-Capture: watcher`.
- **Startup catch-up:** if the working tree differs from ledger HEAD (edits happened while the watcher was down), commit the delta as `human` with `Attribution-Capture: catchup`. Correct so long as no agent ran unhooked during the gap; the `catchup` trailer preserves the caveat.
- Stale-claim GC on a timer.
- **Filesystem risk:** the vault lives on a mounted Windows filesystem (`~/windows/...`); inotify delivery can be unreliable on such mounts. The watcher must fall back to `watchdog`'s `PollingObserver` (interval ~2 s) if inotify events fail a self-test at startup. Polling at this corpus size is cheap.
- **Liveness enforcement:** the service runs as systemd `Type=notify` with `WatchdogSec=30`; the daemon sends `READY=1` on startup and `WATCHDOG=1` each loop tick (plain `NOTIFY_SOCKET` datagrams, ~10 lines of stdlib socket code — no dependency). A hung watcher gets restarted by systemd itself rather than merely reported by `attr status`.

Manual escape hatches: `attr snap [path]` (force a snapshot, author=human) and `attr status` (watcher liveness, uncaptured drift, pending claims).

### 4.5 The audit presumption

“Any in-scope change not claimed by an agent hook is human.” This holds exactly when every agent that edits covered paths runs with capture active. Agent capture travels with harness config (hooks) or invocation discipline (shim); watcher outages only _coarsen_ human snapshots, never misattribute. Therefore the audit guarantee is scoped to: covered paths × hooked agents. `attr audit` states this scope in its output.

## 5. Analysis Engine — Token-Origin Graph

A faithful implementation of the WikiWho model (Flöck & Acosta, WWW 2014; 95% precision on Wikipedia gold standard; our per-save deltas are far finer than Wikipedia revisions, so accuracy should exceed theirs).

**Deliberate decision — algorithm, not codebase:** we implement the paper's Algorithm 1 ourselves rather than depending on the reference `wikiwho` package or its Rust port. The reference is bound to MediaWiki dump inputs, wiki-markup tokenization, and Wikipedia vandalism filters; our tokenizer must be markdown-aware, and our additions (normalized hashing, rename following, incremental cache, descent overlay) sit on the graph's internals. The paper's worked example (Figs. 2–3) is our conformance fixture; a one-off differential test against the reference implementation on a synthetic revision sequence is an optional Phase-2 check if conformance doubt ever arises. Do not swap in the reference package. Per covered file lineage:

- **k-partite graph:** snapshots → paragraphs → sentences → tokens, arcs = containment with position labels.
- **Hash matching first:** paragraph and sentence nodes are keyed by a hash of their _normalized token sequence_ (whitespace collapsed — so reflowing/rewrapping lines is invisible; R4). A unit whose hash exists anywhere in the file's history is re-linked wholesale: moves keep origins with only a new position arc; reverts/reintroductions re-attach to the _original_ author. No diffing for matched units.
- **Diff the rest:** unmatched sentences are diffed token-wise (`difflib`) against the previous snapshot's unmatched tokens. Tokens the diff marks new get origin Θ = current snapshot (and thereby its author).
- **Determinism:** no ML, no randomness; rebuild is bit-identical (§2 invariant).

### 5.1 Tokenization — built on `scripts/draftdown.py`

Per the paper's finding that tokenization is where attribution quality is won or lost. The vault already contains the canonical parser for the drafts' dialect: `scripts/draftdown.py` ("DraftDown") handles CriticMarkup, fenced/inline draftnotes and keepnotes, backtick `?` comments, inline `^[…]` footnotes (nesting, escapes), reference-footnote continuation rules, heading count-annotations, and frontmatter — all non-CommonMark syntax — with offset-preserving masking and its own test suite, shared with `wordcount_toc.py`/`lint_draft.py`/`generate_draft.py`. The engine builds on it rather than reimplementing:

- **Bucket classification:** draftdown's extraction/masking assigns every span a bucket — body prose, proper-footnote body, inline footnote, draftnote, keepnote, non-counting apparatus (code, math, links' URLs). Every token carries its bucket tag. Attribution covers all buckets; _reporting_ distinguishes them: `attr audit --submitted-only` checks body + proper footnotes — the same definition as `wordcount_toc.py`'s primary count — since LLM text surviving in a draftnote never enters the submitted paper. Default audit output shows both totals.
- **Word tokens:** draftdown's `_WORD_RE` (words with approved internal connectors `'’/-`) is the base word definition — consistent with the official word counts — extended with punctuation and markdown-functional characters (`_`, `*`, backtick, `[`, `]`, `(`, `)`, `#`, `>`) as separate tokens so adding emphasis never re-attributes a word. Citation keys (`@slug`), footnote markers, and wiki-links tokenize as units.
- **Sentence boundaries** (draftdown does not segment sentences): regex on `.?!` with an abbreviation guard list ("cf.", "e.g.", "p.", "ff.", Bekker-style "417a20") plus block boundaries. Paragraphs: blank-line separated blocks within a bucket. If calibration shows mis-splits, swap in `pysbd` (rule-based, deterministic) behind the tokenizer interface.
- **Decision — no stock markdown parser** (markdown-it-py etc.): they don't know the dialect, and a second parser beside draftdown creates two disagreeing views of the same text. draftdown _is_ the proper parser for these files. Revisit only if the drafts ever migrate to pure CommonMark.
- **Cache coupling:** the engine's cache key includes a content hash of `draftdown.py` — it evolves with the drafting workflow, and any change to it must invalidate the graph. Tokenizer-specific rules live in `tokenizer.py`, versioned the same way.

### 5.2 Cache

Derived graph persisted in `.attribution/cache/graph.sqlite`, keyed by (ledger tip commit, engine version, tokenizer config hash). Incremental: new snapshots extend the graph; any key change triggers full rebuild (cheap at this scale).

## 6. Descent Overlay and Break Rule

The graph answers "who typed these bytes." The overlay answers "does this passage descend from an LLM draft," with identity that breaks.

### 6.1 Descent edges and taint roots

When a sentence is not hash-matched, the token diff yields which predecessor sentence(s) share its surviving tokens; each such link becomes a **descent edge** (splits/merges give multiple parents). Walking descent chains backward, the **taint root** a₀ of a sentence is its state immediately after the most recent _agent-authored_ snapshot that touched it.

### 6.2 Signals (each in [0, 1])

1. **Survival** `surv(s)` — fraction of s's tokens with agent-origin Θ (from the graph; cumulative over history for free — Halfaker's content-persistence measure restricted to agent tokens).
2. **Edit similarity** `editSim(s, a₀)` — 1 − TER against the taint root, computed with **sacrebleu**'s TER implementation (the MT community's maintained reference; insertions, deletions, substitutions, and block shifts counted as single operations, per Snover et al.), clamped to [0, 1]. Pinned version — it sits in the engine path and participates in the determinism contract.
3. **Vocabulary overlap** `vocab(s, a₀)` — Jaccard similarity of content words (small built-in English stopword list), order-insensitive; catches restructured-but-same-vocabulary paraphrase.

Comparisons are **root-anchored, never step-chained**: per-step decay schemes launder identity through churn (twenty trivial edits ≠ a rewrite); anchoring to a₀ requires genuine cumulative divergence, exactly as HTER compares final text to the machine original.

### 6.3 Break rule

Descent identity _persists_ while **any** signal exceeds its threshold; it _breaks_ only when **all** fall at or below (the agreed strict conjunction):

```
break(s) ⟺ surv ≤ 0.20 ∧ editSim ≤ 0.50 ∧ vocab ≤ 0.50     (defaults; config §4.1)
```

- **Sticky:** once broken, a lineage stays broken. Re-tainting happens only via new agent-origin tokens, which start a new root through the token layer.
- **Multiple roots** (merges): evaluated per root; identity persists if any root holds it.
- Thresholds live in the report layer only — changing them relabels lineage instantly, no rebuild.
- **Optional fourth signal** (off by default, behind config flag): embedding cosine similarity to a₀ for semantic-paraphrase strictness; adds an ML dependency, so excluded from the core.
- **Audit mode ignores all of this:** any surviving agent-origin token fails the audit, thresholds notwithstanding. Descent/break governs only lineage display and the worklist's "still descended" tier.

### 6.4 Calibration

`attr calibrate`: replay real revision history (the RePaper draft's main-repo history approximates a ledger — checkpoint commits separate LLM sessions from human revision), sample sentence lineages near the break boundary, present each with its signals, and record the author's keep/break judgment. Fit thresholds to those judgments. Calibration data stored under `.attribution/calibration/` for re-fitting.

## 7. Reports (CLI: `attr`, in `scripts/attribution/`)

| Command | Output |
|---|---|
| `attr worklist [file]` | Spans with surviving agent tokens or unbroken descent, ranked by max signal; per span: location, counts, signals, taint-root snapshot ref |
| `attr audit [file \| --all] [--submitted-only]` | Strict check; exit 0 only if zero agent-origin tokens survive; lists violations; reports catchup/marker-mode caveat windows and the guarantee's scope. `--submitted-only` restricts to body + proper footnotes (the wordcount_toc.py primary-count definition); default shows both totals |
| `attr lineage <file> <locator>` | A sentence's ancestry chain: each version, author, snapshot, signals — the revision archaeology view. Locator: a line number or a quoted substring unique in the file |
| `attr blame <file>` | Terminal per-sentence origin coloring (WhoColor-style) |
| `attr stats [--since]` | Contribution shares and survival curves per author |
| `attr report <file>` | Agent-facing per-unit status (§7.2) |
| `attr snap`, `attr status` | Capture utilities (§4.4) |

Output is plain text (Helix/terminal-friendly); `--json` on every command for scripting. Terminal rendering (blame tinting, worklist tables) uses **rich**; the viewer's HTML is generated from a **jinja2** template. Both live strictly in the report layer — engine output is unaffected by their versions.

### 7.1 Viewer — `attr view [file]`

Terminal output is right for checks and worklists, wrong for _reading_ annotated prose. `attr view` renders a **static, self-contained HTML report** (inline CSS/JS, per-file data embedded as JSON, no server, no external requests) to `.attribution/report/` and prints the path (`--open` launches the browser). Ignored by the main repo alongside cache/claims.

- **Reading pane:** the current draft as rendered prose. Spans with surviving agent-origin tokens get a strong highlight; sentences with unbroken descent get a softer tint scaled by their maximum signal; clean text stays plain. A legend keys highlight → meaning.
- **Inspection:** clicking a sentence opens a detail panel: its three signals, author/snapshot of each surviving agent token, and the taint root a₀ side-by-side with the current version (word-level diff coloring), plus the full ancestry chain (the `lineage` view, visually).
- **Modes:** toggle worklist (only flagged spans, ranked), audit (violations only, plus capture-caveat windows), and blame (every sentence tinted by origin author — WhoColor-style).
- **Index page:** `attr view --all` also writes an index listing scoped files with surviving-token and open-descent counts.

The viewer is a pure presentation of engine output (same JSON the CLI emits); it computes nothing itself, so it can never disagree with the CLI.

### 7.2 Agent interface — `attr report`

LLM agents working in the vault query attribution state through the same CLI (they have shell access; no extra protocol needed). `attr report` is the purpose-built entry point, designed for **token economy**: one line per unit, terse fixed-width fields, no prose.

```
attr report <file> [--by sentence|paragraph] [--only flagged] [--format tsv|jsonl]
```

Default output (`--by paragraph`, tsv): `unit  lines  tokens  agent_tokens  descent  max_signal  status` where `status ∈ clean|tainted|descended`. `--by sentence --only flagged` gives an agent the exact rewrite targets in a handful of lines. `--format jsonl` adds taint-root refs and per-signal values for when the agent needs depth on one unit.

Intended uses: an agent orienting before an edit session ("which parts are the user's — don't touch"), checking its own footprint after edits, or drafting a rewrite worklist with the user. The command is read-only; agents never write to the ledger except through the capture layer (§4), which is not under their control.

A session-protocol note (CLAUDE.md, added at rollout): agents working on covered drafts should run `attr report --only flagged` at session start rather than reconstructing provenance from git history.

## 8. Testing

`pytest` in `scripts/`, alongside existing tests:

- **Unit:** tokenizer (markdown cases: emphasis wrap, citekeys, footnotes); normalization (reflow-invariance); sentence splitting (abbreviation guards); edit-similarity (shift = one op); Jaccard.
- **Graph:** the WikiWho paper's worked example (Fig. 2/3) as a fixture; move, revert, reintroduction, paragraph-split (sentence hashes survive), merge/split descent edges.
- **Property:** determinism (rebuild ≡ incremental); reflow/reorder invariances; break-rule stickiness and monotonicity — implemented with **hypothesis**, generating random edit sequences (insert/delete/move/split/merge) and asserting the invariants hold across them.
- **Integration:** scripted edit sequences against a temp vault — synthetic hook claims + watcher events, including the claim race, catch-up on watcher restart, and rename following.
- **End-to-end:** replay a slice of real RePaper history; assert audit and worklist outputs against hand-checked expectations.
- **Viewer:** golden-file test — fixed engine JSON in, generated HTML compared against a checked-in expectation; plus an assertion that the HTML embeds no external resource references.

## 9. Rollout

1. **Phase 1 — capture:** ledger + Claude Code hook + watcher (+ Codex shim decision after checking installed Codex hook support). Runs silently, accumulates ground truth. Verify with `attr status` for a few sessions.
2. **Phase 2 — origin engine:** graph + `attr audit`, `attr blame`, `attr stats` (token-origin only), plus `attr view` in blame/audit modes (origin highlighting, no descent data yet).
3. **Phase 3 — descent:** overlay, break rule, `attr worklist`, `attr lineage`, viewer detail panels (signals, root comparison, ancestry chain) and worklist mode, then `attr calibrate` on replayed history.

Phase 1 first is deliberate: capture gaps are the only unrecoverable loss (§2), so the ledger should start filling before analysis exists.

**Risks:** inotify on the Windows mount (mitigated: polling fallback, §4.4); Codex hook uncertainty (mitigated: marker shim with documented hazard, §4.3); tokenization edge cases in heavy-markdown drafts (mitigated: single-module tokenizer, versioned, cache-invalidating, fixture-tested).

## 10. Research Anchors

- Flöck & Acosta, _WikiWho: Precise and Efficient Attribution of Authorship of Revisioned Content_, WWW 2014 — token-origin model, hash-matched hierarchy, reintroduction handling.
- Snover et al. 2006 (TER/HTER); Specia & Farzindar — degree-of-revision measurement against the machine original; TM fuzzy-match convention (~75%) informing thresholds.
- Halfaker et al. / Wikimedia _Content persistence_ — token survival as an established measure.
- Litt et al., _Peritext_ (CSCW 2022) — span identity anchored to stable IDs, conceptual model for taint spans; CRDT runtime deliberately not adopted (sequential editing; diff-inferred ops make char-IDs redundant; hash matching beats CRDTs on moves/reverts).
- Spangher et al., _NewsEdits_ (NAACL 2022); _Re3_ (2024) — sentence alignment across revisions at scale.
- Faigley & Witte 1981 — surface vs. meaning-changing revision; motivates the conjunction break rule and the optional semantic signal.
