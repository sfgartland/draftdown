# Palimpsest — unit identity, root granularity, and warm-path cost

Status: draft for review
Date: 2026-08-19
Base: branch `palimpsest-phase3` at `65801cc`
Supersedes nothing; extends `2026-08-17-palimpsest-attribution-design.md` (§5, §6)
Evidence: `docs/superpowers/handoffs/2026-08-18-palimpsest-phase3-poc.md` (branch version)

## 1. Why

The Phase 3 descent overlay is complete and reviewed, but its own proof-of-concept
against the real corpus concluded that the break thresholds do not work (POC §4,
answer: "No"). This spec fixes the causes rather than retuning around them.

Four measured problems:

- **D2 — units fragment.** `tokenizer._units` starts a new paragraph whenever
  `previous.bucket != current.bucket`, and sentences cannot cross a paragraph
  edge. A line mixing body prose, an inline `` ` `` comment, a draftnote fence
  and a citation shreds into micro-units: 46 "sentences" on one line, 728 units
  across 122 prose lines. Roots are minted over one fragmentation and signals
  measured over another. This is the stated root cause of every §4 and §5
  pathology.
- **Root granularity.** A root covers every lexical token of the containing
  sentence, so an agent fixing one token stamps the whole sentence. 87 of 852
  still-descended records (10.2%) carry the predicted false-positive signature;
  the worked case has Claude at 3% of the sentence, flagged through four
  successive measurements.
- **D3 — copied agent prose is invisible to the overlay.** 1,783 Claude tokens
  (7.6% of all agent tokens) carry zero descent records.
- **Warm-path cost.** Essentially all of a 61–79 s warm command is spent getting
  the graph into memory: 46.5 s re-tokenising every surviving file to validate
  the cache, plus 52.5 s serialising the result to JSON for an integrity digest.

## 2. Invariants

Any change here must preserve both. They are the reason the system is trusted.

- **INV-1 — agent presence comes from the token layer, never from lineage
  absence.** Copied LLM prose must never read as clean. Every rule below is
  triggered by token origins, never by the observing snapshot's agent.
- **INV-2 — `audit()` and `AuditReport` stay byte-identical.** `audit()` reads
  only `result.files` token origins and never touches `result.lineages`
  (`reports.py`). Pinned by
  `test_audit_exit_codes_and_shape_are_unchanged_by_phase_three`.

INV-2 carries real risk in Part 3, because `parents` and `origins` are assigned
in shared loops in `engine._inherit_units` and `engine._inherit_local`. Diffs
touching those functions must be kept mechanically separable: a slip in the
`min(origins, ...)` selection or the conflict branch changes the audit verdict.

## 2a. What this system is accountable for

The goal is transparency and accountability in LLM-aided drafting, under a
specific and deliberately narrow standard set by the author:

> Ideas arriving from a model in conversation are fine and are not tracked.
> What must be accounted for is **machine-written text that is still present**
> — prose that would read as, or be detectable as, AI-generated.

This standard decides several things at once, and they should not be relitigated
piecemeal:

- The **lexical** signal family in `descent.py` is correct. It measures surviving
  machine wording, which is exactly the object of the standard.
- The **embedding / semantic signal is rejected**, not deferred (see §10). It
  measures whether an *idea* survives, which the author has ruled out of scope.
- A lineage **break is a true and desirable outcome**: if the wording was
  genuinely rewritten, the machine text is gone. Breaking is not laundering.
- **Materiality thresholds belong in Layer 2 only.** Layer 1 must never acquire
  one — the any-surviving-token audit failure is the system's only crisp
  guarantee and the thing a disclosure can lean on.

Three layers, with different jobs and different error tolerances:

| Layer | Question | Unit | Thresholds |
|---|---|---|---|
| 1 — forensic | which bytes came from where | token, and contiguous agent runs | never |
| 2 — wording descent | does machine wording survive here | root's hull span | yes (report layer) |
| 3 — disclosure | what would I show a supervisor | file / project | n/a |

Empirical basis for the lexical family, measured on the branch's own
`descent.py` (sacrebleu 2.5.1) over a 16-token root:

| rewrite | edit | vocab |
|---|---|---|
| verbatim | 1.00 | 1.00 |
| restructure — same words, clauses swapped | 0.88 | 1.00 |
| genuine paraphrase — same move, new words | 0.12 | 0.00 |
| term-preserving rewrite | 0.31 | 0.13 |

Reshuffled machine prose stays flagged (TER charges a clause swap one shift);
genuinely rewritten prose does not. Both are the wanted behaviour.

## 3. Part 1 — Unit identity (fixes D2)

**Prose** is exactly `reports._SUBMITTED_BUCKETS` = `{body, proper_footnote}`.
Everything else draftdown emits — `apparatus`, `inline_footnote`, `draftnote`,
`keepnote`, and fence languages — is **transparent apparatus**. Reusing the
existing constant avoids a second, divergent vocabulary.

Changes, all in `tokenizer.py`:

1. `_units` splits paragraphs on blank lines, and on transitions between two
   *different prose* buckets (so body prose and a footnote's prose stay
   distinct). Transitions into or out of apparatus split nothing.
2. `_hash_unit` hashes prose tokens only. Editing an inline `?`-comment
   therefore leaves the enclosing sentence's identity untouched — the property
   that makes this safe for a comment-heavy drafting workflow.
3. `_ends_sentence` is consulted on prose tokens only, so apparatus punctuation
   stops terminating sentences.
4. `_ends_sentence` gains an ellipsis guard: a `.` adjacent to another `.` is
   internal. Observed live on the current draft — line 151 produces two bare
   `.` units from `[...]` inside a quotation.

Consequent change in `engine._inherit_units`: `norms` and the
`origins[offset]` walk are built over the unit's **prose** indices rather than
`range(unit.start_token, unit.end_token)`, and the
`parents[index] = selected.start_token + offset` mapping becomes a prose-to-prose
zip. Apparatus tokens inside a unit's span go unassigned there and fall through
to the existing partial and span-match passes exactly as unmatched tokens do
today.

## 4. Part 2 — Roots are origin groups

This replaces both the current whole-sentence rule and the separately-worded D3
rule with one minting rule.

**Rule.** For each sentence, partition its lexical tokens by
`(origin.agent, origin.commit)` where `origin.agent` is a known agent. Mint one
root per group **not already covered by an inherited root**, anchored at that
group's origin commit and agent, with `norms` = that group's token norms.

**Precedence against Part 3.** Carriage wins; minting is the fallback. Where
Part 3 carries a source sentence's lineage through the copy channel, the copied
group is already covered and mints nothing — so a copy inherits the source's
accumulated drift and breaks rather than restarting at an empty frontier. The
mint below therefore fires only where no lineage is available to carry: agent
tokens whose source lineage no longer exists (the source path was deleted), or
which were never tracked (tokens inherited from the pre-hook `unknown`
baseline). Both parts are needed; neither subsumes the other.

This subsumes three cases that were previously separate:

- the observing agent's own fresh tokens (today's `_retaints`);
- copied prose whose tokens resolve to an earlier origin (D3) — anchored at the
  original authorship, so drift is measured from where the prose was actually
  written;
- a sentence that inherits *some* root but gains agent tokens of an uncovered
  group (e.g. a merge of a rooted human-revised sentence with a copied agent
  sentence). The previously-worded "inherits no root" trigger was dead here.

Per-group minting also fixes an undercount: `lineage._signals` counts survival
with `token.origin.commit == root.commit`, so agent prose authored across two
commits could never have all its tokens count as surviving under a single root.

**Minimum mint size, counted over content tokens.** Do not mint a root when the
group's **non-stopword** token count is below `root_min_tokens` (new config key,
sibling of the existing `copy_min_tokens`), reusing `descent.STOPWORDS` — the
system's existing operational definition of non-content words, already used by
`vocabulary_overlap`. The criterion is distinctiveness, not raw count: three
surviving function words are not a detectable AI pattern by any mechanism
(stylometric and watermark tests alike need tens of tokens), while three
distinctive content words might be. A 1–3-token root also yields signals
quantized to {0, ⅓, ½, 1}, on which no threshold is meaningful.

INV-1 is untouched: the token layer still flags those tokens, `audit` still
fails, and `worklist` tier 1 still fires on `agent_tokens > 0`. Only a degenerate
descent *identity* is suppressed.

### 4.1 The signals must be redefined with the root

This is the correction that makes Part 2 work at all. The parent chain links
**only norm-identical tokens** — verified at all three sites:
`_consume_previous_unit` requires `previous_unit.norm_hash == unit.norm_hash`
*and* `previous_norms == current_norms`; `_inherit_local` assigns
`parents[current_index]` only inside `if tag != "equal": continue`;
`_inherit_partial` assigns no parents at all.

So the descendants of a root's tokens are always an order-preserving
subsequence of `root.norms` with identical norms. Since `descent.edit_similarity`
is `1 − TER/100` normalized by the reference (`root_norms`), a deletions-only
comparison gives `editSim = |desc| / |root|` **exactly**, and
`vocabulary_overlap` gives `|desc types| / |root types|`. Comparing the bare
descendant set against the root would therefore collapse the three-signal break
rule into one signal — or, under the `origin.commit == root.commit` reading of
survival, make it identically 1.0 so that **no lineage could ever break**.

Definitions, binding:

- **`survival` denominator is `|root.norms|`, mandatorily.** Not the current
  sentence length (today's behaviour), and not the descendant count. Deleting
  root tokens must drive survival down; a shrinking denominator would hide it.
- **`survival` counts content tokens only** — non-stopword descendants over
  non-stopword root size. Function words are what a rewrite cannot avoid
  reusing, so counting them inflates survival exactly where the standard needs
  it to fall. Measured: through a genuine paraphrase of a 16-token root, the
  surviving tokens were `['a', 'it']` — **zero content tokens**, yet a
  lexical-token survival count reads 2/16 rather than 0/N. `root.norms` still
  stores **all** lexical tokens, because TER must see the function words to
  judge structure; only the survival *count* is content-scoped.

  Recorded caveat: topic nouns are unavoidable in a philosophical rewrite
  (someone writing on *Naturphilosophie* will reuse "nature"), so content-aware
  survival counts them as retention. Held-descended is the safe error direction
  under §2a's standard, but this is the parameter calibration should watch.
- **`edit_similarity` and `vocabulary_overlap` compare `root.norms` against the
  contiguous hull of the descendants' current positions** — not against the bare
  descendant subsequence. Precisely: let `lo` and `hi` be the lowest and highest
  current token indices among the root's surviving descendants; the hull is every
  **lexical** token in `[lo, hi]`, in current order, bounded by the containing
  sentence. Lexical-only matches `_signals`' existing rule that punctuation
  carries no authorship. An empty descendant set gives an empty hull, hence
  `(0, 0, 0)` — the break. This restores an independent dimension: human insertions
  interleaved among surviving agent tokens lower editSim while survival stays
  high, and the hull excludes the untouched human remainder of the sentence, so
  the §5 whole-sentence false positive does not come back.

  Recorded caveat: a **pure sentence split** breaks the lineage of whichever
  child keeps the smaller share, over wording no word of which changed.
  `LineageTracker._advance` restricts a root's surviving descendant set to the
  current sentence's token range, while `survival`'s denominator is the whole
  root's content size — so each child of a split measures its own share against
  the *entire* root. Measured against the engine on a 20-content-word agent
  paragraph with nothing edited but an added period: splitting the last word
  off leaves the head at (0.95, 0.95, 0.95) and the tail at (0.05, 0.05, 0.05),
  broken, while the tail is verbatim machine text; splitting the same paragraph
  four ways leaves all four children at (0.25, 0.25, 0.25) and none broken.

  No threshold set fixes it. A split is a deletion-only edit from each child's
  point of view, so the hull equals the descendant subsequence and all three
  signals collapse to the same fraction — visible in both figures above — and
  any threshold that breaks one breaks all three; a floor low enough to spare
  the tail spares real rewrites too. It is also sticky, by the break rule's
  own design: the frontier is a Pareto-minimal record of every triple ever
  measured, so once the tail has broken no later revision restores it, and no
  fresh root is minted for it either, because no agent touched it. This is
  structural, not a threshold choice, so it is **not** covered by the
  deferred-calibration carve-out; the
  calibration pass should treat a break in a short sentence adjacent to a live
  one as a possible split artefact rather than a rewrite, and should not read
  the resulting break counts as a measurement of how much machine wording was
  revised away.

  Two measurement-level answers were considered and deliberately not taken —
  union-measuring a root's children as a single unit, and carrying the parent's
  verdict to the child holding the majority of the root — because both change
  the measurement itself, and calibration is already deferred. What ships
  instead is presentational, and it removes the visible harm: §7b's REWRITTEN
  section no longer claims a broken span's wording "no longer counts as
  machine-authored", and annotates every row that still carries agent or
  unresolved-origin tokens with the count, so a split artefact cannot be read
  as a clean verdict.

**Merge semantics.** `LineageTracker._inherit` merges frontiers by root when two
parents share one. The new per-root descendant sets must be **unioned in the same
place**; taking either parent's set drops the other branch's survivors and
understates survival.

**Expectation setting.** This does not drop the 10.2% figure to zero while the
agent's tokens still survive: the root shrinks to those tokens, they survive, so
survival reads 1.0 and the sentence stays flagged — which is defensible, since
the token layer flags it too. The real payoff is at deletion: once the human
removes those tokens the descendant set empties, the triple goes to (0,0,0) and
the lineage breaks. Today such sentences stay flagged forever at zero surviving
agent tokens.

**Frontier shape.** Descendant sets are monotone non-increasing (a deleted token
is never re-linked; `_inherit_local` gives a reintroduced token `parents = None`,
and a global exact-unit rematch restores origins but not parents). Per-root
triples therefore trend monotonically and frontiers converge toward one element.
This is expected, not a bug — record it so it is not "fixed" later. The pruning
argument in `lineage.prune` is unaffected: it is pointwise over triples and
assumes nothing about how they are generated.

## 5. Part 3 — Cross-file lineage carriage

Without this, a break does not survive relocation. A sentence breaks, the human
moves it to another file; `_analyze_file` inherits the agent origins via the
exact index but sets `parents = None` for cross-file inheritance ("a cross-file
copy is provenance inheritance, not local descent", `engine.py:277`), so no root
inherits, Part 2 mints a fresh root with an empty frontier, and `breakrule.resolve`
reports `(True, 0.0)` — an affirmative wrong verdict on prose the author already
rewrote past the break. Delete-and-reintroduce has the same shape.

The existing property test cannot see this: `test_a_break_survives_every_later_revision`
constructs `DescentSignals` directly and folds them with `prune`; it never drives
the engine through a move.

**Design.** Carry lineage through the copy channel rather than minting bare roots:

1. Extend the candidates published by `engine._publish` (and the span-index
   candidates) with a reference to the source sentence's lineage state.
2. Reorder the completed-files loop in `_replay` so `tracker.observe` runs before
   `_publish` (currently `_publish` at line 189, `observe` at 191). `observe`
   touches no index, so the published candidate can then carry roots, frontiers
   and ancestry.
3. A copy inherits the source's identity, including its breaks.

This is what spec R3 ("attribution must survive text moving within or between
covered documents") already demands, and which neither the current code nor a
bare-mint rule delivers.

Extend `test_a_break_survives_every_later_revision`, or add a sibling, that
drives the real engine through a cross-file move and a delete-and-reintroduce.

## 6. Part 4 — Report honesty

- **D4.** The fix wave made TSV/text/viewer render `n/a` for an empty frontier;
  the residual `0.000` paths in `attr lineage` and `attr report`'s `max_signal`
  column follow. JSON/JSONL keep full float fidelity.
- **D6.** The `descended` worklist tier is empirically empty on this corpus (0
  items; the tier needs a sentence with no agent and no unknown token while 96%
  of the vault reads unknown). Report the tier's emptiness rather than presenting
  an unreachable tier as a working feature. The reason is stronger than
  "empirically empty": verbatim-retyped machine prose exact-rematches in
  `_inherit_units` and gets its agent origins back, landing in tier 1, so
  token-clean-but-descended requires an alignment accident. Build nothing on it.
- **Hull spans (new).** The actionable datum under §2a is *which clause* still
  carries machine wording, and nothing currently exposes it: `WorkItem` carries
  the sentence unit's `start`/`end`, `attr lineage` prints `root.norms` without
  saying where the survivors sit, and the viewer highlights tokens (forensic)
  and sentences (descent). Emit per-root `hull_start`/`hull_end` character
  offsets — the `Token.start`/`end` extrema of the root's surviving descendants —
  in `attr lineage` and worklist JSON, and highlight the hull in the viewer.
  Report layer only; the descendant sets are already required by Part 2.
- **`--broken` view and style handoff (new).** A break is a falsifiable claim —
  "this span no longer carries machine wording" — and freshly broken spans are
  where style residue would hide. Broken roots survive in
  `SentenceLineage.roots` (`breakrule.resolve` skips them but `lineage.result()`
  keeps them), so a `worklist --broken` listing recently-broken hulls as
  "rewritten — style check advised" is a pure report addition. The author's
  `style_arbiter.py` (`projects/Research Paper/drafts/`, with
  `ANTITHESIS_PATTERNS`, `BANNED_WORDS`, `SIGNPOST_PATTERNS` and `--json`) can
  then be run over those spans.

  **One-directional, strictly.** Style verdicts must never be imported into
  attribution output: a style pass is a text judgement, and must never read as
  provenance clearance. Pattern-without-provenance — a word-by-word rewrite that
  preserves the model's cadence — is real, is invisible to this system by
  construction, and belongs to the style tool. This system does not attempt it.
- `TaintRoot`'s docstring says "a sentence's state immediately after the agent
  snapshot that tainted it". Under Part 2 an anchor may name a state that never
  existed at that path. Update the docstring to the new contract in the same
  commit, and note that `attr lineage`'s missing-record prose needs the same.
- `test_an_agent_copy_of_indexed_prose_mints_no_taint_root` pins current
  behaviour explicitly as *not endorsed*; it gets inverted here.

## 7. Part 5 — Warm-path cost

Both are behaviour-preserving and independently testable.

- **C1 — stop re-tokenising to validate the cache.** `_cache_matches_events`
  (`engine.py:82`) calls `_current_sources`, which tokenises all 278 surviving
  files (46.5 s) purely to compare tokens, sentences and paragraphs.
  `_current_sources` has exactly one caller, so this is pure warm-path waste.
  Store a per-file content SHA-256 (new column; the `files` table has none) and
  compare hashes. Tokenise nothing on the hit path.
- **C2 — stop materialising the payload to hash it.** `_payload_digest`
  (`store.py:44`) builds `result.to_json()` — a ~270 MiB string — for a SHA-256.
  It runs on **both** write (`store.py:279`) and read (`store.py:544`), so it
  costs twice. Feed the same canonical row order into the hash incrementally.

## 7a. Part 6 — Contiguous agent runs (Layer 1, forensic)

A report-layer pass over `file.tokens` grouping consecutive tokens by origin,
emitting maximal contiguous agent-authored runs. Runs may cross sentence
boundaries, so derive them from the token layer directly rather than from roots.

**Emit ledger byte pointers, not norms.** `(current span, origin commit, origin
path)`, so the exact original bytes are recoverable from the ledger blob. The
norm pipeline is lowercased, punctuation-stripped and lexical-filtered
(`tokenizer.tokenize`), and is therefore unusable as input to any external test
that needs the surface form.

Motivation is watermark detection, whose properties bound what this can claim:
detection is a statistical test over a run of tokens (order tens, not one), it
requires the provider's key and the provider to have watermarked at all, and it
degrades precisely under heavy interleaved revision because the green-list
seeding context is broken. **Absence of a watermark is never evidence of human
authorship.** No thresholds live in this layer.

## 7b. Part 7 — `attr disclose` (Layer 3)

A per-file and per-project statement assembling data that already exists in
`AnalysisResult`: agent sessions and commits (`CommitInfo`), token totals
(audit's counts), live hulls, broken-and-rewritten spans, and capture gaps
(`CaptureCaveat`) — plus the two limits in §11, stated in the output rather
than left implicit.

Its gate is **not** `_is_open_descent`, which is nearly dead on a 96%-unknown
corpus. The gate is "anything with a story to disclose": any agent token, any
live root, or any broken root.

## 8. Testing

- **D2:** unit tests over lines mixing body prose with inline comments,
  draftnotes, citations and footnotes; a regression pinning that editing an
  inline comment does not change the enclosing sentence's `norm_hash`; ellipsis
  cases.
- **Part 2:** the survival-denominator rule and the hull comparison each get a
  direct test, since both are the kind of thing a later refactor would
  "simplify" back into the broken form. A property test that a root's signals
  are independent — that editSim can fall while survival holds.
- **Part 3:** engine-driven cross-file move and delete-reintroduce, asserting the
  break survives.
- **INV-2:** `test_audit_exit_codes_and_shape_are_unchanged_by_phase_three` must
  pass unmodified throughout, and `AuditReport` re-verified byte-identical
  against the merge base as the fix wave did.
- Re-run the POC against a fresh replica to confirm the §5 signature count and
  the D3 blindness both move as predicted.

## 9. Rollout

`tokenizer.py`, `engine.py` and `lineage.py` are all `store._hashed_sources()`
entries, and C1 adds a schema column, so the derived cache invalidates.
`ENGINE_VERSION` goes `origin-v3` → `origin-v4`.

Everything merges to master in a single merge, so the vault rebuilds **once**.
Ordering within the branch is for review clarity only and does not affect that.

`breakrule.py` stays out of `_hashed_sources()` (per the Phase 3 fix wave), so
retuning a threshold still costs nothing.

## 10. Out of scope

- **`attr calibrate`** (spec §6.4) — deferred by the user's own scope decision,
  and meaningless until this spec lands changes what the signals measure.
- **The embedding / semantic signal (§6.3) — rejected, not deferred.** It
  measures whether an *idea* survives a rewrite. Per §2a the author has ruled
  that ideas arriving from a model in conversation are fine and out of scope;
  what must be accounted for is surviving machine *wording*. Strike the
  "optional fourth signal" paragraph from the parent spec §6.3 in the same
  commit, with this rationale recorded, so it is not re-proposed later.

  Corollary: the parent spec's break-rule gloss ("drifted far enough to count as
  the human's own") is now literally correct as a claim about wording, and needs
  no reframing.
- **The cold-rebuild rewrite.** `_inherit_units` is 79% of a replay because
  `_publish` never dedupes candidates, so a lookup's bucket grows with the number
  of times that text has ever been published. This is a Phase-2 algorithm and a
  redesign; it wants its own spec.

## 11. Limits of the claim — must appear in disclosure output

Two things this system cannot see. Both are documented rather than solved, by
decision; neither is a defect to be fixed inside this spec.

**The paste gap — the material one.** Spec §4.6's presumption is "any
post-baseline in-scope change not claimed by an agent hook is human", and
`watcher_core.py` implements exactly that: the agent is `codex` if a marker file
is present, otherwise `human`. So text pasted from a chat window is captured and
attributed **human** — not unknown — with no root minted, because no hook
claimed it.

Under §2a's standard this is the worst case the system can produce: verbatim
machine prose, recorded as the author's own, reported clean. The accountability
claim this system supports is therefore *"machine text that entered through a
hooked agent is tracked"*, **not** *"this draft contains no undisclosed machine
text."* Disclosure output must say so in those terms.

The only mechanical check against it would be a watermark scan over human- and
baseline-attributed runs — **which Part 6 does not currently provide** (correction ruled during
execution). `attr runs` emits contiguous runs whose origin is a *known agent*; it explicitly
excludes human- and unknown-attributed spans, which is exactly where this gap lives. Extending it
to emit human/baseline runs is a small, well-defined follow-up, but it does not exist today, and
the disclosure output must not imply otherwise. Any such scan would carry all of Part 6's stated
weaknesses.
Solving capture properly — an editor- or clipboard-side path rather than a
watcher heuristic — is out of scope here and wants its own design. A
large-single-snapshot-insertion heuristic was considered and rejected for this
spec: it fires on legitimate moves, restores and imports, and a false accusation
of undisclosed AI use is worse than a known blind spot.

**The ideation boundary.** If a model supplies an outline or a line of argument
and the author types every word, no token is agent-authored and the ledger is
blind in principle. Under §2a's standard this is *by design* — ideas from
conversation are not tracked — so the capture boundary and the accountability
standard coincide. Disclosure must still state it, or a reader may infer the
stronger claim.

## 12. Open risks

- **Lineage carriage covers the exact-unit index only, not the span index (implementation
  delta, ruled during execution).** Part 3 step 1 above says to extend "the candidates published
  by `engine._publish` (and the span-index candidates)". Only the exact-index path was
  implemented. Consequence: a **cross-file partial copy** — prose copied at below whole-unit
  granularity, caught by span matching rather than exact-unit matching — does not inherit the
  source's roots, frontiers or breaks, and mints a fresh root instead.

  Scope of the gap: INV-1 is unaffected, because the token layer still carries agent origins
  through span matching, so `audit` still flags the prose and it can never read as clean.
  Within a file, `_inherit_local` carries lineage through the ordinary parent chain, so the gap
  is specific to *cross-file* partial copies. The resulting error is **over**-flagging (prose
  already rewritten past a break reports as freshly descended), which is the safe direction
  under §2a's accountability standard.

  Why deferred rather than implemented: a span match covers a token range that need not align
  to sentence boundaries, so "which source sentence's lineage does this carry, and how do
  descendants remap?" is a genuine design question, not a mechanical follow-on. It should not
  be decided hastily inside the plan's highest-INV-2-risk task, which also touches the origin
  assignment path.


- Part 3 edits functions that also assign origins. This is the INV-2 hazard;
  mitigation is separable diffs plus the pinned audit test.
- Part 3 reorders `observe` and `_publish` within the completed-files loop. The
  claim that this is safe rests on `observe` touching no index, which holds — but
  the reorder also changes what is visible **within a single event**: a file
  copied from another file in the same commit would now see the source's lineage
  published before its own analysis, where today it cannot. That may be an
  improvement, but it is a semantic change and needs its own test rather than
  being assumed benign.
- Duplicate sentences within one file can already lose lineage state:
  `_consume_previous_unit` consumes the single previous unit for one copy and
  returns `None` for the other, so `_parents` returns `()` and the record
  vanishes. Pre-existing, but under Part 2 it also zeroes a descendant set. At
  minimum this gets a pinned test.
- `root_min_tokens` has no empirically justified default yet. Pick one from the
  corpus during implementation rather than guessing here.
