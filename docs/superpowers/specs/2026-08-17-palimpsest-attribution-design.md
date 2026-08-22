# Palimpsest — LLM Contribution Tracking for Tandem-Edited Drafts

**Status:** approved design
**Date:** 2026-08-17
**Working name:** _Palimpsest_ (a manuscript whose earlier writing shows through beneath the current text). CLI name: `attr`. Both provisional.

## 1. Problem and Requirements

The author tandem-edits paper drafts with LLM agents (Claude Code, Codex) in Helix, under a hard rule: **no LLM-generated text may remain in submitted writing.** Current practice (checkpoint commits before LLM sessions; git as the record) gives before/after diffs per session but no durable, queryable answer to "which spans of the current draft were introduced by an LLM, and which passages still descend from an LLM draft after my revisions?"

Requirements, as agreed:

- **R1 — Worklist.** For any draft, list the spans that still contain LLM-introduced text or descend from an LLM revision, ranked, so they can be rewritten.
- **R2 — Audit.** An audit-grade check: fail when a draft contains known surviving LLM-introduced tokens and demonstrate that result from a tamper-evident record. Pre-existing text whose provenance cannot be established is explicitly `unknown`: it warns and makes the historical portion inconclusive, but is never guessed to be human or AI.
- **R3 — Identity across revisions and files.** Attribution must survive text moving within or between covered documents, deletion-and-reintroduction, copying a substantial phrase into another file, and incremental revision over many rounds. A revised passage remains identifiably "descended from an LLM version" until the descent identity **breaks** by an explicit, tunable rule.
- **R4 — No surface impositions.** No in-file markers, no CriticMarkup, no required formatting conventions (explicitly: no semantic line breaks). Files stay byte-for-byte as the author writes them.
- **R5 — Main repo untouched.** The vault's real git history stays curated and user-triggered (standing rule: no commits unless the user says so). All capture happens out of band.
- **R6 — Low token cost.** Attribution must not depend on agents self-reporting; capture is enforced by harness hooks and filesystem watching, costing zero prompt tokens.
- **R7 — Honest baseline.** Every Markdown file already present in the covered corpus at rollout starts as `unknown`, because the existing prose is an inseparable mixture. Baseline content must not be inferred as human merely because Palimpsest first observed it outside an agent session.

### Non-goals and stated limitations

- **Mechanical provenance plus captured textual identity, not idea detection.** The system records which process caused bytes to change and recognizes exact normalized sentences, paragraphs, and conservative long token spans previously seen anywhere in the captured corpus. Thus a substantial copied or verbatim-retyped span can inherit its earlier provenance across files. It cannot recognize semantic derivation, short commonplace phrases, or paraphrases that fall outside the explicit descent rules. The audit claim is correspondingly about captured textual lineage, never idea origin.
- **Not real-time collaboration.** Editing is strictly sequential (author or agent, never concurrently). No CRDT runtime; the CRDT literature contributes ideas (stable identity, span anchoring — Peritext), not machinery.
- **Not the whole vault.** Coverage is every Markdown file under `projects/`, including tracked, untracked, and Git-ignored files, except everything under `projects/_Archive/` (§4.1). Notes and generated files elsewhere in the vault are unaffected.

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
- **Author encodes the actor or epistemic state:** `Unknown <unknown@attribution>`, `Severin <human@attribution>`, `Claude <claude@attribution>`, `Codex <codex@attribution>`. New agents are a config entry, not a schema change. `unknown` is not an agent and cannot be collapsed into `human` or any LLM identity.
- **Commit message trailers** carry structured metadata:
  - `Attribution-Agent: unknown|human|claude|codex`
  - `Attribution-Capture: baseline|hook|watcher|catchup|manual`
  - `Attribution-Session: <session id>` when the capturing hook knows it
- **Renames** are detected by git; the engine follows them so token identity survives file moves/renames.
- `catchup` commits (§4.5) mark reduced-confidence windows; `attr audit` reports them.

At the approved rollout boundary, the current experimental ledger is deliberately discarded without backup and rebuilt from the working tree (§4.2). From the new unknown baseline onward, retention is append-only and history is never rewritten. Size is a non-issue at this corpus scale (git delta compression; the WikiWho paper's own materialization results support this).

## 4. Capture Layer

### 4.1 Scope config

`.attribution/config.toml` (tracked in the main repo — it is policy, not state):

```toml
[scope]
paths = [
  "projects/**/*.md",
]
exclude = ["projects/_Archive/**"]
include_ignored = true

[agents]      # git author identities
unknown = "Unknown <unknown@attribution>"
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"

[thresholds]  # §6.3
surv  = 0.20
edit  = 0.50
vocab = 0.50

[matching]    # §5
copy_min_tokens = 12
```

Inclusion is evaluated against the filesystem rather than the main repository's index: tracked, ordinary untracked, and ignored `.md` files are equally covered. The exclusion wins over every inclusion rule. Files beneath `projects/_Archive/` must never be staged into the ledger, watched, analyzed, or reported. New top-level project directories are picked up automatically. Every capture path—not only baseline creation—uses path-scoped force-add semantics when `include_ignored` is true. Catch-up enumerates the covered filesystem so a newly created ignored file cannot remain invisible to Git status.

### 4.2 Destructive unknown-baseline rebuild

The active watcher is stopped before rebuilding. The rebuild deletes `.attribution/ledger.git` without retaining a backup, invalidates derived caches and stale claims, initializes a fresh shadow repository, and creates exactly one content-bearing baseline commit:

- title: `baseline: pre-existing project prose`
- author and trailer: `Unknown <unknown@attribution>` / `Attribution-Agent: unknown`
- capture trailer: `Attribution-Capture: baseline`
- tree: every currently existing covered `.md` file, force-added where necessary so main-repo ignore rules cannot silently omit it

The empty administrative `ledger init` commit may precede it but carries no text. The rebuild refuses to run while the watcher is active and requires an explicit destructive confirmation flag. The watcher refuses to classify an empty ledger's working-tree contents as human; if no baseline exists, it reports an initialization error instead of running catch-up. After the baseline is verified, the service restarts and subsequent edits use ordinary capture semantics.

### 4.3 Agent capture — Claude Code (hook, exact)

Project `.claude/settings.json` gains a `PostToolUse` hook matching `Edit|Write|MultiEdit|NotebookEdit`, running `scripts/attribution/hook_snapshot.py`. The hook:

1. Reads the tool payload from stdin; extracts `file_path`. Exits silently if the path is out of scope.
2. Writes a **claim**: `.attribution/claims/<blake2-of-content>.json` containing path, content hash, agent name, timestamp, session id.
3. Commits the file to the ledger with the agent author and `Attribution-Capture: hook`.

Hooks travel with the harness config: whenever Claude Code runs in this project, capture is active. This is what makes the audit presumption safe (§4.6).

### 4.4 Agent capture — Codex (shim)

Codex CLI hook support varies by version; verify at implementation time. Two designs, in order of preference:

1. **Hooks, if the installed Codex supports post-edit hooks:** same script, same claims — exact attribution.
2. **Fallback — active-agent marker:** a wrapper (`codex-tracked`) touches `.attribution/agent-active-codex` for the lifetime of the Codex process. While the marker exists, the watcher attributes in-scope changes to Codex instead of human. Documented hazard: a human save into a covered path _during_ a Codex run would be misattributed; mitigated by the marker being per-run (not per-session) and by the author's actual workflow (no simultaneous editing). The audit report flags files whose history contains marker-mode Codex commits.

`zllm.py` and other in-repo scripts: if any ever writes to covered paths, instrument it directly with the same claim-plus-commit call (it is first-party code); until then, nothing to do.

### 4.5 Human capture — watcher

A Python daemon (`scripts/attribution/watcher.py`, `watchdog` library) run as a systemd user service:

- Watches `projects/` itself non-recursively (for Markdown directly at that level and new child-directory events), plus each existing non-archive immediate child directory separately and recursively; debounces 2 s of quiet per file. When a new immediate child directory appears, the root manager schedules it recursively unless excluded; removing or moving a child removes or updates that watch. This avoids recursively registering `projects/_Archive/` and prevents the prior whole-vault startup traversal failure. Runtime filtering applies the same include/exclude rules before capture.
- On a settled change: hash the content; if a claim with this hash exists and is fresh (≤ 60 s), the event is already captured by a hook — delete the claim, done. Otherwise commit as `human` with `Attribution-Capture: watcher`.
- **Startup catch-up:** if the working tree differs from ledger HEAD (edits happened while the watcher was down), commit the delta as `human` with `Attribution-Capture: catchup`. Correct so long as no agent ran unhooked during the gap; the `catchup` trailer preserves the caveat.
- Stale-claim GC on a timer.
- **Filesystem risk:** the vault lives on a mounted Windows filesystem (`~/windows/...`); inotify delivery can be unreliable on such mounts. The watcher must fall back to `watchdog`'s `PollingObserver` (interval ~2 s) if inotify events fail a self-test at startup. Polling at this corpus size is cheap.
- **Liveness enforcement:** the service runs as systemd `Type=notify` with `WatchdogSec=30`; the daemon sends `READY=1` on startup and `WATCHDOG=1` each loop tick (plain `NOTIFY_SOCKET` datagrams, ~10 lines of stdlib socket code — no dependency). A hung watcher gets restarted by systemd itself rather than merely reported by `attr status`.

Manual escape hatches: `attr snap [path]` (force a snapshot, author=human) and `attr status` (watcher liveness, uncaptured drift, pending claims).

### 4.6 The audit presumption

“Any post-baseline in-scope change not claimed by an agent hook is human.” This holds exactly when every agent that edits covered paths runs with capture active. Agent capture travels with harness config (hooks) or invocation discipline (shim); watcher outages only _coarsen_ human snapshots, never misattribute. It makes no claim about baseline text, which remains unknown unless later replaced. Therefore the audit guarantee is scoped to: covered paths × hooked agents × post-baseline history. `attr audit` states this scope and the baseline limitation in its output.

## 5. Analysis Engine — Token-Origin Graph

A faithful implementation of the WikiWho model (Flöck & Acosta, WWW 2014; 95% precision on Wikipedia gold standard; our per-save deltas are far finer than Wikipedia revisions, so accuracy should exceed theirs).

**Deliberate decision — algorithm, not codebase:** we implement the paper's Algorithm 1 ourselves rather than depending on the reference `wikiwho` package or its Rust port. The reference is bound to MediaWiki dump inputs, wiki-markup tokenization, and Wikipedia vandalism filters; our tokenizer must be markdown-aware, and our additions (global normalized hashing, conservative span matching, rename following, bounded derived cache, descent overlay) sit on the graph's internals. The paper's worked example (Figs. 2–3) is our conformance fixture; a one-off differential test against the reference implementation on a synthetic revision sequence is an optional Phase-2 check if conformance doubt ever arises. Do not swap in the reference package. Across the complete covered corpus:

- **k-partite graph:** snapshots → paragraphs → sentences → tokens, arcs = containment with position labels.
- **Global hash matching first:** paragraph and sentence nodes are keyed by a hash of their _normalized token sequence_ (whitespace collapsed — so reflowing/rewrapping lines is invisible; R4). A unit whose hash exists in any earlier snapshot of any covered file is re-linked wholesale: moves and cross-file copies preserve the source token-origin vector; reverts/reintroductions re-attach to the original origins. Matching only consults ledger states strictly earlier than the current commit, so files captured together cannot create circular or order-dependent provenance.
- **Conservative partial-copy matching:** unmatched material is searched for maximal contiguous normalized spans of at least 12 lexical tokens of submitted prose (§5.3) in the global prior-history index. The minimum is configurable and deliberately excludes short commonplace wording. A matched span inherits provenance token by token, including mixed-origin spans. If every candidate history agrees, that origin vector is reused; if candidate histories conflict for a token, that token becomes `unknown` rather than being guessed human or AI.
- **Diff the rest:** unmatched sentences are diffed token-wise (`difflib`) against the previous snapshot's unmatched tokens. Tokens the diff marks new get origin Θ = current snapshot (and thereby its author).
- **Determinism:** no ML, no randomness; rebuild is bit-identical (§2 invariant).

### 5.1 Tokenization — built on `scripts/draftdown.py`

Per the paper's finding that tokenization is where attribution quality is won or lost. The vault already contains the canonical parser for the drafts' dialect: `scripts/draftdown.py` ("DraftDown") handles CriticMarkup, fenced/inline draftnotes and keepnotes, backtick `?` comments, inline `^[…]` footnotes (nesting, escapes), reference-footnote continuation rules, heading count-annotations, and frontmatter — all non-CommonMark syntax — with offset-preserving masking and its own test suite, shared with `wordcount_toc.py`/`lint_draft.py`/`generate_draft.py`. The engine builds on it rather than reimplementing:

- **Bucket classification:** draftdown's extraction/masking assigns every span a bucket — body prose, proper-footnote body, inline footnote, draftnote, keepnote, non-counting apparatus (code, math, links' URLs). Every token carries its bucket tag. Attribution covers all buckets; _reporting_ distinguishes them: `attr audit --submitted-only` checks body + proper footnotes — the same definition as `wordcount_toc.py`'s primary count — since LLM text surviving in a draftnote never enters the submitted paper. Default audit output shows both totals.
- **Word tokens:** draftdown's `_WORD_RE` (words with approved internal connectors `'’/-`) is the base word definition — consistent with the official word counts — extended with punctuation and markdown-functional characters (`_`, `*`, backtick, `[`, `]`, `(`, `)`, `#`, `>`) as separate tokens so adding emphasis never re-attributes a word. Citation keys (`@slug`), footnote markers, and wiki-links tokenize as units.
- **Sentence boundaries** (draftdown does not segment sentences): regex on `.?!` with an abbreviation guard list ("cf.", "e.g.", "i.e.", "p.", "pp.", "ff.", "ibid.", "esp.", "vol.", Bekker-style "417a20") plus block boundaries. "no." is deliberately not guarded: the English word ends sentences far more often in these drafts than the number abbreviation appears. Paragraphs: blank-line separated blocks within a bucket. If calibration shows mis-splits, swap in `pysbd` (rule-based, deterministic) behind the tokenizer interface.
- **Decision — no stock markdown parser** (markdown-it-py etc.): they don't know the dialect, and a second parser beside draftdown creates two disagreeing views of the same text. draftdown _is_ the proper parser for these files. Revisit only if the drafts ever migrate to pure CommonMark.
- **Cache coupling:** the engine's cache key includes a content hash of `draftdown.py` — it evolves with the drafting workflow, and any change to it must invalidate the graph. Tokenizer-specific rules live in `tokenizer.py`, versioned the same way. The same digest covers every other module that decides attribution — `engine.py`, `span_match.py`, `models.py` — so an undeclared change to the matching rules invalidates the graph on its own, rather than depending on the author remembering to bump the engine version.

### 5.2 Cache

Derived graph persisted in `.attribution/cache/graph.sqlite`, keyed by (ledger tip commit, engine version, tokenizer/source hash, analysis-config hash). `origin-v1` identified the pre-release preview cache. The first integrated Phase 2 engine uses `origin-v2`: after that preview cache was built, the exact-source/local-diff isolation correction changed audit semantics in `engine.py` without changing the other cache-key inputs, so the engine version must invalidate the preview result. The `origin-v2` engine captures the ledger tip once, replays exactly the immutable history ending at that SHA, and records that same SHA in both the result and cache key even if `main` advances during replay. An exact-key hit loads the complete graph. A miss performs a correctness-first full replay and transactionally evicts the prior metadata root and all foreign-key-cascaded child rows before committing the replacement, so storage is bounded to exactly one complete graph. The existing live `origin-v1` cache remains untouched until final rollout analysis; that invocation misses under `origin-v2` and replaces the stale graph — including when it was written under an older table schema, which is dropped on open rather than allowed to fail the replacement. Incremental extension is a deferred optimization. Every future semantic engine change should still bump the engine version to mark the generation, but correctness no longer depends on remembering to: the source digest covers `engine.py` and `span_match.py` too.

### 5.3 Apparatus and the copy channel

Apparatus is **transparent to the copy channel, not a break in it**. The conservative partial-copy index selects its minimal windows over submitted-prose positions only — `PROSE_BUCKETS`, body and proper footnotes, the same definition `--submitted-only` and `wordcount_toc.py` use, and the one this system has. Prose either side of an inline `? comment`, a fenced draftnote, a keepnote, an inline footnote or a footnote marker is therefore contiguous in window space: a window spans the gap in prose terms, a maximal span extends across it, and the identity of copied prose does not depend on what scaffolding happens to sit inside it. This is what unit identity has always done one layer up — a unit's hash covers its prose token sequence and nothing else, so editing a comment cannot perturb the sentence around it — and the copy channel now states the same rule in its own coordinates rather than being the last place that read a comment as a boundary.

The rule changed because the bucket-blind index under-reported machine authorship. Measured on purpose-built fixtures against `copy_min_tokens = 12`: pasting a twenty-two-word agent-authored passage and dropping one four-word comment into it in the same save attributed twelve words to the agent and ten to the human who saved the paste; moving the comment one word earlier, so that neither side reached the minimum, attributed **none** of the twenty-two; dropping or renumbering a single footnote marker inside the passage did the same. The identical paste with no annotation attributed all twenty-two correctly. Every stranded fragment falls through to the event agent, which on a human save is `human` — so the trigger for a passage reading as the author's own was whether an apparatus token happened to be byte-identical between source and copy, a fact with no bearing on who wrote the prose. Under-reporting is the dangerous direction for this system's claim: text presented as the author's own when a model wrote it is the failure that matters, and over-attribution is safe. A probe in the opposite direction confirms the new rule does not over-reach in repairing this: where twelve agent-authored words are pasted, a comment dropped after them, and sixteen words the author wrote himself follow, closing the prose gap pulls over none of the sixteen, because the maximal-extension walk still stops at the first differing prose norm.

**This is a trade and not only a repair, and the losing side has to be named.** Choosing window positions over prose also changes what `copy_min_tokens` counts. The minimum has always been specified as twelve lexical tokens; under the blind rule it was counted over the raw sequence, so a comment's words counted toward it exactly as prose did. Counted over the prose projection they no longer do, and the minimum now means twelve lexical tokens *of submitted prose*. There is therefore a band — copied prose of fewer than twelve words, carrying an annotation that made up the difference — where the old rule anchored and the new one does not, and in that band the new rule reports **less** machine authorship than the old. Measured on the same fixtures: eight agent-authored words carrying a four-word comment, source and copy identical, attributed eight of eight to the agent under the blind rule and none of eight under this one. That is the dangerous direction. It is accepted deliberately rather than worked around, and the fixture that measures it is kept as a test so that it stays a decision.

It is accepted because the anchor it gives up was never evidence about prose. Two reasons, and the second is the weightier. First, the old anchor held only while the comment survived the copy byte-identically: shift a word inside the annotation, or renumber the marker beside it, and the same eight words read as the author's own again — the arbitrariness this whole section exists to remove, merely operating at the threshold instead of in the middle of a run. Second, and worse, blind counting did not enforce the threshold it names. Because scaffolding counted, a window could reach twelve on almost no prose at all: measured, **one** agent-authored word standing beside an eleven-word comment inherited the agent's origin under the blind rule, and four words beside a longer comment did the same. The minimum exists to exclude short commonplace wording — to require enough matching text that coincidence is implausible — and an author's own annotation cannot supply that assurance about prose he may not have copied. Keeping the old count would mean holding two incompatible rules at once: apparatus transparent when window *positions* are chosen and load-bearing when window *size* is measured. Twelve words of prose is what the minimum was always meant to name.

The net direction is still strongly toward fuller reporting — the corpus-scale audit of this change gained agent attribution on 4,934 tokens and lost it on 139, each of the 139 accounted for — but "gained" and "lost" is the right vocabulary for it, not "repaired".

Two things transparency is not. It is not **exclusion**: apparatus is skipped when window positions are chosen, never used to cut a fragment out and search it alone, which would re-split the run and let a short fragment flanked by comments fall under the minimum and be minted to the current editor — the same false-clean failure by another route. And it is not **inheritance**: apparatus is spanned by a match without belonging to it and receives no origin through this channel, exactly as exact-unit matching assigns only a unit's prose indices and leaves the comment inside a matched sentence with whoever wrote it. Every token still carries an origin, as §5.1 requires; what changed is which tokens a *copy* can carry provenance into. The change alters what the analysis means, so it is declared: `ENGINE_VERSION` goes `origin-v4` → `origin-v5`, and every cached graph built under the old rule is invalidated rather than silently mixed with results built under the new one.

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
- **No fourth signal:** embedding cosine similarity to a₀ was considered for semantic-paraphrase strictness and struck, not deferred — it measures idea-descent, and idea-descent is out of scope per the author's standard. This system's claim is about wording that descends from machine text, not about where an idea came from.
- **Audit mode ignores all of this:** any surviving known-agent-origin token fails the audit, thresholds notwithstanding. Unknown tokens warn but do not fail. Descent/break governs only lineage display and the worklist's "still descended" tier.

### 6.4 Calibration

`attr calibrate`: replay real revision history (the RePaper draft's main-repo history approximates a ledger — checkpoint commits separate LLM sessions from human revision), sample sentence lineages near the break boundary, present each with its signals, and record the author's keep/break judgment. Fit thresholds to those judgments. Calibration data stored under `.attribution/calibration/` for re-fitting.

## 7. Reports (CLI: `attr`, in `scripts/attribution/`)

| Command | Output |
|---|---|
| `attr worklist [file]` | Spans with surviving agent tokens, unbroken descent, or unknown origin. Known-agent spans rank first by risk, followed by unknown review/rewrite candidates; per span: location, counts, signals where applicable, and origin/taint-root snapshot ref |
| `attr audit [file \| --all] [--submitted-only]` | Strict check; exits nonzero only when known-agent-origin tokens survive. Unknown tokens produce a prominent warning that their origin is inconclusive, with separate pre-baseline and conflicting-history counts, but do not fail. Lists violations and reports catchup/marker-mode caveat windows plus the guarantee's covered-path, hooked-agent, and post-baseline scope. `--submitted-only` restricts to body + proper footnotes; default shows both totals |
| `attr lineage <file> <locator>` | A sentence's ancestry chain: each version, author, snapshot, signals — the revision archaeology view. Locator: a line number or a quoted substring unique in the file |
| `attr blame <file>` | Terminal per-sentence origin coloring (WhoColor-style) |
| `attr stats [--since]` | Contribution shares and survival curves per author |
| `attr report <file>` | Agent-facing per-unit status (§7.2) |
| `attr snap`, `attr status` | Capture utilities (§4.5) |

Output is plain text (Helix/terminal-friendly); `--json` on every command for scripting. Terminal rendering (blame tinting, worklist tables) uses **rich**; the viewer's HTML is generated from a **jinja2** template. Both live strictly in the report layer — engine output is unaffected by their versions.

### 7.1 Viewer — `attr view [file]`

Terminal output is right for checks and worklists, wrong for _reading_ annotated prose. `attr view` renders a **static, self-contained HTML report** (inline CSS/JS, per-file data embedded as JSON, no server, no external requests) to `.attribution/report/` and prints the path (`--open` launches the browser). Ignored by the main repo alongside cache/claims.

- **Reading pane:** the current draft as rendered prose. Spans with surviving known-agent-origin tokens get a strong highlight; unknown spans get a distinct warning treatment; sentences with unbroken descent get a softer tint scaled by their maximum signal; known-human text stays plain. A legend keys every treatment to its meaning.
- **Inspection:** clicking a sentence opens a detail panel: its three signals, author/snapshot of each surviving agent token, and the taint root a₀ side-by-side with the current version (word-level diff coloring), plus the full ancestry chain (the `lineage` view, visually).
- **Modes:** toggle worklist (only flagged spans, ranked), audit (violations only, plus capture-caveat windows), and blame (every sentence tinted by origin author — WhoColor-style).
- **Index page:** `attr view --all` also writes an index listing scoped files with surviving-token and open-descent counts.

The viewer is a pure presentation of engine output (same JSON the CLI emits); it computes nothing itself, so it can never disagree with the CLI.

### 7.2 Agent interface — `attr report`

LLM agents working in the vault query attribution state through the same CLI (they have shell access; no extra protocol needed). `attr report` is the purpose-built entry point, designed for **token economy**: one line per unit, terse fixed-width fields, no prose.

```
attr report <file> [--by sentence|paragraph] [--only flagged] [--format tsv|jsonl]
```

Default output (`--by paragraph`, tsv): `unit  lines  tokens  agent_tokens  unknown_tokens  descent  max_signal  status` where `status ∈ human|unknown|tainted|descended|mixed`. `--by sentence --only flagged` gives an agent the exact rewrite targets in a handful of lines. `--format jsonl` adds origin refs, taint-root refs, and per-signal values for when the agent needs depth on one unit.

Intended uses: an agent orienting before an edit session ("which parts are the user's — don't touch"), checking its own footprint after edits, or drafting a rewrite worklist with the user. The command is read-only; agents never write to the ledger except through the capture layer (§4), which is not under their control.

A session-protocol note (CLAUDE.md, added at rollout): agents working on covered drafts should run `attr report --only flagged` at session start rather than reconstructing provenance from git history.

## 8. Testing

`pytest` in `scripts/`, alongside existing tests:

- **Unit:** tokenizer (markdown cases: emphasis wrap, citekeys, footnotes); normalization (reflow-invariance); sentence splitting (abbreviation guards); edit-similarity (shift = one op); Jaccard.
- **Graph:** the WikiWho paper's worked example (Fig. 2/3) as a fixture; move, revert, reintroduction, paragraph-split (sentence hashes survive), merge/split descent edges; cross-file sentence/paragraph copy; 12-token partial copy; below-threshold non-match; mixed-origin span copying; conflicting histories resolving to unknown; and same-commit files remaining order-independent.
- **Property:** determinism (immutable-tip rebuild ≡ exact-key cache hit); reflow/reorder invariances; break-rule stickiness and monotonicity — implemented with **hypothesis**, generating random edit sequences (insert/delete/move/split/merge) and asserting the invariants hold across them.
- **Integration:** scripted edit sequences against a temp vault — destructive unknown-baseline rebuild, tracked/untracked/ignored Markdown inclusion, archive exclusion, synthetic hook claims + watcher events, the claim race, catch-up on watcher restart, cross-file copies, rename following, and refusal to catch up an uninitialized ledger as human.
- **End-to-end:** replay a slice of real RePaper history; assert audit and worklist outputs against hand-checked expectations.
- **Viewer:** golden-file test — fixed engine JSON in, generated HTML compared against a checked-in expectation; plus an assertion that the HTML embeds no external resource references.

## 9. Rollout

1. **Phase 1 — capture:** discard the experimental ledger, establish the unknown baseline across all non-archive project Markdown, then run the ledger + Claude Code hook + watcher (+ Codex shim decision after checking installed Codex hook support). Verify the rebuilt baseline manifest, archive exclusion, service health, and ordinary capture with `attr status`.
2. **Phase 2 — origin engine:** graph + `attr audit`, `attr blame`, `attr stats` (token-origin only), plus `attr view` in blame/audit modes (origin highlighting, no descent data yet).
3. **Phase 3 — descent:** overlay, break rule, `attr worklist`, `attr lineage`, viewer detail panels (signals, root comparison, ancestry chain) and worklist mode, then `attr calibrate` on replayed history.

Phase 1 first is deliberate: capture gaps are the only unrecoverable loss (§2), so the ledger should start filling before analysis exists.

**Risks:** inotify on the Windows mount (mitigated: polling fallback, §4.5); Codex hook uncertainty (mitigated: marker shim with documented hazard, §4.4); tokenization edge cases in heavy-markdown drafts (mitigated: single-module tokenizer, versioned, cache-invalidating, fixture-tested).

## 10. Research Anchors

- Flöck & Acosta, _WikiWho: Precise and Efficient Attribution of Authorship of Revisioned Content_, WWW 2014 — token-origin model, hash-matched hierarchy, reintroduction handling.
- Snover et al. 2006 (TER/HTER); Specia & Farzindar — degree-of-revision measurement against the machine original; TM fuzzy-match convention (~75%) informing thresholds.
- Halfaker et al. / Wikimedia _Content persistence_ — token survival as an established measure.
- Litt et al., _Peritext_ (CSCW 2022) — span identity anchored to stable IDs, conceptual model for taint spans; CRDT runtime deliberately not adopted (sequential editing; diff-inferred ops make char-IDs redundant; hash matching beats CRDTs on moves/reverts).
- Spangher et al., _NewsEdits_ (NAACL 2022); _Re3_ (2024) — sentence alignment across revisions at scale.
- Faigley & Witte 1981 — surface vs. meaning-changing revision; motivates the conjunction break rule and the optional semantic signal.
