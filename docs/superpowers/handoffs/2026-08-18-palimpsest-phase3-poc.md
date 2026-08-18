# Palimpsest Phase 3 — proof of concept against the real ledger

2026-08-18. Read-only run of the Phase-3 descent overlay against a throwaway
replica of the live vault. The point of the exercise was to find out what
breaks on real prose before any performance work starts, so this document
leads with what is wrong.

**Headline:** the overlay runs, the pruning is provably correct, and the
`origin-v2` → `origin-v3` eviction works. But the unit it measures — a
"sentence" — is not stable across revisions of this corpus, and that single
fact makes the three signals, and therefore the thresholds, largely
meaningless as they stand. Of the 20 identity breaks it reported, 15 are
tokenizer artefacts and 3 are empty units; 2 are real. Calibrating the
thresholds on top of the current sentence unit would be calibrating noise.

**On performance, the headline is the opposite of what it first looked like.**
Measured against the *recorded* `origin-v2` baseline the cold rebuild appears
3–4× slower — but that baseline is 90 commits older. Run at the same ledger
tip, the Phase-2 engine lands at 1052.7 s, *inside* Phase 3's own 600.3 –
1106.9 s spread for the identical workload: **run-to-run variance exceeds the
effect being measured, so there is no measurable Phase-3 regression.** Direct
instrumentation says the same thing far more sharply, and it is what the
recommendation rests on: the descent overlay is 2–3.6 % of a replay, while the
Phase-2 exact-unit matcher `_inherit_units` is 79 %, and the warm path
re-tokenises every file before it will trust its own cache (46.5 s). §7.

---

## 1. What was run, against what

The live vault was never written to. A throwaway replica was built at
`/tmp/palimpsest-poc` from the live `.attribution/ledger.git` and
`config.toml`, with the ledger's own tree materialised into it and
`core.worktree` repointed.

Soundness of the replica, checked before any number below was trusted:

| check | result |
|---|---|
| ledger tip at copy start / copy end / replica | `269f3f58b3e9` in all three |
| in-scope `.md` on disk vs tracked by the ledger | 278 / 278 |
| `attr status` | `baseline: unknown`, **`uncaptured drift: 0`**, `pending claims: 0`, `hook failures: none` |
| replica ledger tip after all analysis | `269f3f58b3e9`, unchanged — the analysis wrote nothing to the ledger |
| live vault `.attribution/cache/graph.sqlite` after the run | still `2026-08-18 12:13:22`, 314 626 048 B — untouched |

The live ledger tip did move during the exercise (`269f3f58` → `d5f0260d`).
That is the watcher capturing the user's concurrent edits; nothing here wrote
to it.

Corpus: **360 revision events**, **278 files**, **53 980 sentences**,
**819 039 tokens**.

`attr stats --json` on the replica:

```json
{"counts":{"claude":23337,"human":8439,"unknown":787263},
 "shares":{"claude":0.0285,"human":0.0103,"unknown":0.9612}}
```

The pre-Phase-3 reference (claude 21 596 / human 1 883 / unknown 782 404) was
taken at an earlier ledger tip; the `human` count has grown because the
watcher has been capturing a full day of the user's editing since. The token
layer is unchanged in kind.

---

## 2. Cold rebuild and cache size, versus origin-v2

The first Phase-3 run **did** miss the `origin-v2` cache and evict it
transactionally. A genuine 300 MiB `origin-v2` graph was copied into the
replica first; after the run, `SELECT engine_version FROM cache_meta` returned
a single row, `origin-v3`.

Versus the **recorded** `origin-v2` baseline — which, it turns out, is not a
like-for-like comparison; see below:

| | origin-v2 recorded baseline | origin-v3 | apparent factor |
|---|---|---|---|
| cold full replay | 189 s (3 m 09 s) | **774.7 s (12 m 55 s)** under memory pressure; **600.3 s (10 m 00 s)** on a second, lightly instrumented run with memory free | 3.2× – 4.1× |
| warm read, whole CLI command | 38 s | **61.2 – 79.1 s** over six commands (227.2 s once, under swap) | ≈ 1.6× – 2.1× |
| cache file on disk | 300.05 MiB | 300.05 MiB (unchanged — SQLite reused the pages the evicted v2 graph freed) | — |

**That comparison is confounded, and the confound is the whole story.** The
recorded 189 s baseline was taken at ledger tip `0368f5a5` — **271 commits**.
The replica is at `269f3f58` — **361 commits**, 90 more, added in the 2½ hours
between them. §7 item 8 shows replay cost is superlinear in commit count, so a
33 % longer history is not a small correction.

So I ran the **Phase-2 engine itself** (`ac15ea6`'s `scripts/`, `ENGINE_VERSION
= origin-v2`, exported to a scratch tree) against a replica at the **same
361-commit tip**. Same corpus, same ledger, both engines — but, as the next
paragraphs set out, not a quiet machine and not a clean pair:

| at the same 361-commit tip | Phase 2 (`ac15ea6`) | Phase 3 (`HEAD`) |
|---|---|---|
| cold full replay | 1052.7 s | 600.3 s / 774.7 s / 1106.9 s (three runs) |
| warm read | 97.5 s | 61.2 – 79.1 s (whole CLI) |
| cache payload, `VACUUM INTO` | **271.7 MiB** | **272.2 MiB** |

**Do not read 1052.7 vs 600.3 as a 1.75× speedup — it is noise, and it cannot
be anything else.** The Phase-2→Phase-3 diff only *adds* work to the replay
(the `parents` bookkeeping, `LineageTracker.observe`, lineage persistence);
nothing is removed. Phase 3 therefore cannot genuinely be faster than Phase 2
on the same input, so the gap is a measurement artefact and reporting it as a
speedup would just replace one overclaim with its mirror image.

Neither side was measured on a quiet machine, and I did not control for it:

- The Phase-2 cold run held 15:59:30 → 16:17:03. A *second* full engine replay
  (`/tmp/palimpsest-growth`, created 16:00:50, writing until 16:19:49) ran in
  another process across essentially that whole window, on a box already at
  13 GB of 15.7 GB committed with swap near exhaustion.
- Phase 3's 600.3 s run overlapped the CLI batch of 15:09:51 → 15:17:07 —
  seven warm loads of a 300 MB graph.

So the loads differed and both are contaminated. What the numbers *do* support
is the weaker, sufficient claim: **Phase 2's single 1052.7 s sits inside
Phase 3's own 600.3 – 1106.9 s spread for the identical workload. Run-to-run
variance (≈ 1.8×) is larger than the effect being measured, so there is no
measurable Phase-3 cold regression — and no measurable improvement either.**

The cache comparison is the one clean number in that table: **+0.5 MiB**, and
it is exactly the overlay. The whole `lineages` table is **534 882 bytes** —
346 KB of root norms, 76 KB of ancestry norms, 16 KB of frontier floats —
against 819 039 token rows. **Cache size is not a Phase-3 problem.**

**The recommendation in §7 does not rest on this noisy pair.** It rests on the
instrumented *shares* within a single process — `_inherit_units` at 79 % of a
replay against the descent overlay's 2–3.6 % — which are internally consistent
regardless of how contended that process was, because contention scales the
whole run. That two-orders-of-magnitude separation is what says to attack
`_inherit_units` and leave the overlay alone; the same-tip pair only rules out
the *opposite* conclusion, that Phase 3 introduced the cost.

What remains true either way is that the tool takes ten to eighteen minutes to
replay a one-day-old ledger — already past the point where it can be run
casually, and the ledger only grows. That cost is overwhelmingly Phase-2 cost,
and §7 says where it lives.

One further caveat on every wall-clock figure here: the machine was under real
memory pressure for much of the session — 13 GB of 15.7 GB committed by the
user's own work, swap exhausted at the worst point — and every number is a
single run. Treat all of them as order-of-magnitude, and prefer the
within-process shares wherever a decision depends on them.

Peak RSS sampled during the cold rebuild was **1.37 GB**. A process holding two
graphs at once peaked at 3.57 GB, which is what pushed the machine into swap.

---

## 3. What the overlay actually found

| | count | share |
|---|---|---|
| sentences in scope | 53 980 | |
| sentences carrying a lineage record | **872** | 1.6 % of all sentences |
| …carrying a taint root | 872 | 100 % of records |
| …**still descended** at the default thresholds | **852** | 97.7 % |
| …**broken** | **20** | 2.3 % |
| …carrying superseded ancestry (re-tainted at least once) | 121 | 13.9 % |
| …with more than one live root | 2 | 0.2 % |
| …with an **empty** frontier (last snapshot was the agent's own) | 312 | 35.8 % |
| worklist `descended` tier / viewer descent overlay fires | **0** | — |

Ancestry runs up to depth 5. Frontier sizes after Pareto pruning: 312 empty,
535 of size 1, 24 of size 2, 2 of size 3, 1 of size 4. **The pruning is doing
its job** — the largest stored frontier in the whole vault is four triples.

All 872 records live in **14 files**, all under
`projects/ReSem -- Kants early reception/`. That is expected: the ledger only
began capturing on 2026-08-17 and the ReSem paper is what has been edited
since.

`attr audit` on the ReSem draft: **3 535 Claude tokens, 2 040 of them in
submitted body + proper footnotes, exit 1**, alongside 1 649 human and 7 586
unknown (all pre-baseline, zero conflicting-history). The pre-Phase-3
reference on this file was 3 577 / 2 082 at an earlier ledger tip — a
difference of 42 and 42 tokens, i.e. the day's editing, not a change in what
the audit measures.

---

## 4. Do the break thresholds look right on real prose? **No.**

They are close to inert, and where they do fire they mostly fire on the wrong
thing.

### 4.1 They barely move anything

Sweeping the whole plausible band changes almost nothing:

| thresholds (surv / edit / vocab) | still descended, of 872 |
|---|---|
| 0.10 / 0.30 / 0.30 (strict) | 861 |
| **0.20 / 0.50 / 0.50 (defaults)** | **852** |
| 0.30 / 0.70 / 0.70 (loose) | 844 |
| 0.20 / 0.50 / 0.00 (vocabulary off) | 867 |
| 0.20 / 0.00 / 0.50 (edit off) | 867 |
| 0.00 / 0.50 / 0.50 (survival off) | 854 |

(Thresholds are upper bounds on the break test, so *lower* numbers make a
break harder and leave more sentences descended — the ordering in that table
is the right way round.)

Seventeen sentences out of 872 — 2 % — separate the loosest setting from the
tightest. The reason is structural, not accidental: `is_broken` requires **all
three** signals to fall below their thresholds at once, so a lineage has three
independent chances to survive. Of the 852 that survive:

| what keeps the lineage alive | count |
|---|---|
| all three signals above threshold (essentially untouched since authorship) | 432 |
| empty frontier — nothing has ever been measured against the root | 312 |
| edit similarity + vocabulary | 100 |
| survival alone | 3 |
| survival + vocabulary | 3 |
| edit alone / vocabulary alone / survival + edit / mixed | 1 each |

That column sums to 854, not 852, because the tally is per *frontier* and two
of the 852 records carry two live roots — hence two frontiers — each.

**36 % of the "still descended" verdicts rest on no measurement at all**, and a
further 51 % on prose nobody has meaningfully revised. That leaves 108
still-descended sentences whose verdict actually turns on a threshold, plus the
20 that broke: **128 of 53 980 sentences in the vault, 0.24 %, are where the
break rule does any work.**

### 4.2 Three sentences, with their signal values

All three are from
`projects/ReSem -- Kants early reception/final-paper/paper-drafting/draft.md`.
Root text is shown as the overlay stores it — normalised, lowercased,
punctuation-stripped.

**(a) Identity held — correct.** Sentence 41, line 51.

> The demand thus sharpens a question it does not answer: if nature is
> explained entirely from itself, why does the account of determinate nature
> require two sciences

Frontier: `(surv 0.283, edit 1.000, vocab 1.000)` and
`(surv 0.407, edit 0.587, vocab 0.583)`. Root: *"the demand thus sharpens a
question it does not answer if nature is explained entirely from itself why
does the account of determinate nature require two sciences and what standing
is left within self-explaining nature for the transcendental the conditions
critical philosophy located in the subject"*. Two fifths of the tokens are
still Claude's and the wording is close. Descended, and it plainly is.

**(b) Identity broke — WRONG.** Sentence 46, line 51 — the *other half of the
same original sentence*.

> — and what standing is left, within self-explaining nature, for the
> transcendental, the conditions critical philosophy located in the subject?

Frontier: `(surv 0.105, edit 0.348, vocab 0.458)` — all three below threshold,
so the lineage is declared broken, permanently. Compare it against the tail of
the same root quoted in (a): it is **verbatim Claude prose**. The user split
one Claude sentence into two; the front half is reported as descended and the
back half — the more literal of the two — as no longer descended at all.

The cause is that the root is the *whole* pre-split sentence while the current
unit is a fragment of it. TER charges the missing front half as deletions,
Jaccard charges its vocabulary as absent, and survival is separately destroyed
by conflicting-history attribution (20 of this fragment's 25 tokens resolve to
`unknown` because the same wording exists in the work-report copies). Three
signals, three different reasons to be wrong about the same sentence.

**(c) Borderline.** Sentence 336, line 133 — the smallest holding margin in the
draft.

> : organic nature, of self-causing, self-maintaining beings, and the
> anorganic, of arrested, "dead" products — "no organic nature, no anorganic.

Frontier: `(surv 0.000, edit 0.333, vocab 0.562)`. Survival and edit are both
under; vocabulary clears 0.50 by **0.062** and that alone keeps the sentence
flagged as LLM-descended. Move the vocabulary threshold from 0.50 to 0.57 and
this verdict flips. It is also, again, a fragment beginning mid-clause with a
colon.

### 4.3 The verdict on calibration

**Do not calibrate the thresholds yet.** I read all 20 breaks. They sort as:

- **15** are sentence-fragment artefacts of the kind in (b) — the current unit
  is a piece of the root, so all three signals collapse for reasons that have
  nothing to do with the author's revision. In full: draft.md sentences 46,
  64, 172, 177, 185, 210, 248, 270, 285, 288, 415, 452, 457, 461, 505.
- **3** are degenerate units with no lexical tokens at all — `[^origination]:`
  in draft.md, `> ?` in `cut-material-3.md`, `` `[^recovery]` `` in
  `section-0-brief.md` — whose root norms are empty, so every signal is 0 by
  definition and the "break" is arithmetic, not evidence.
- **2** are genuine: draft.md sentence 370 (the user replaced a Claude clause
  with their own draftnote question — *"Did I not say that I should cut this
  whole intussusception…"*) and sentence 421 (*"Again, slightly eliptical"*).
  Both are correct verdicts, though in both the root the fragment was paired
  with is a positional accident rather than the sentence it descends from.

So the break rule's precision on this corpus is 2 in 20. §4.1 already showed
its recall is barely threshold-sensitive. Fixing sentence identity has to come
before `attr calibrate`.

Note also what §4.2(b) implies about the other direction: the rule's false
*negatives* are worse than its false positives, because a break is sticky. Once
a fragment like sentence 46 is declared broken it can never be reported as
descended again, no matter how much verbatim Claude prose it still is.

---

## 5. The known false-positive risk, measured

The risk as stated: sentence taint is all-or-nothing, so an agent fixing one
token in a wholly human sentence stamps the **entire** sentence as root `a0`;
the next snapshot then yields survival ≈ 1/12 but editSim ≈ vocab ≈ 1.0, and
because identity persists while *any* signal is above threshold, the sentence
stays flagged indefinitely.

**It is real and it is common.**

| measure | count | share of the 852 still-descended |
|---|---|---|
| carries a frontier triple with `surv ≤ 0.20, edit ≥ 0.95, vocab ≥ 0.95` — the exact predicted signature | **87** | **10.2 %** |
| still descended while the root commit accounts for **more than 0 % but ≤ 25 %** of the current sentence | **98** | 11.5 % |
| …the same counted inclusively (`share ≤ 25 %`, i.e. adding the 19 at exactly 0 %) | 117 | 13.7 % |
| still descended with **zero** surviving tokens from the root commit, having been measured at least once | 18 | 2.1 % |

Distribution of how much of the current sentence the root commit still
accounts for, across all 872 records: 37 at 0 %, 53 at ≤ 10 %, 47 at ≤ 25 %,
53 at ≤ 50 %, 64 at ≤ 90 %, 618 above 90 %.

Worked instance — draft.md sentence 181, line 81:

> [@grant2006, p. 11] that projects the finite organism's purposive structure
> downstream into all matter — the very direction of Kant's teleology, running
> outward from found organisms to nature as a system of ends, reflectively and
> regulatively

Frontier: `(0.016, 1.000, 1.000)`, `(0.019, 0.869, 0.897)`,
`(0.026, 0.639, 0.692)`, `(0.029, 0.557, 0.564)`. Claude accounts for **3 %**
of this sentence's surviving tokens, and it has been flagged as
LLM-descended through four successive measurements — held at the last one by
edit similarity clearing 0.50 by 0.057.

A second-order note on how this interacts with the pruning. That first
`(0.016, 1.000, 1.000)` triple can never itself trigger a break — 1.000 clears
any usable threshold — and nothing will ever dominate it, because no later
triple can have a *lower* survival than 0.016 and also lower edit and
vocabulary. So it is kept in the frontier permanently while contributing
nothing to any verdict. That costs almost nothing in storage; it is worth
recording only because it shows the shape the all-or-nothing root produces:
one dead triple pinned at the moment of the typo fix, plus a run of real
measurements taken against prose the agent never wrote.

---

## 6. Defects found

### D1 — `attr lineage <file> <line>` is unusable on this corpus (**blocking**)

`reports._locate_sentence` treats an all-digits locator as a line number and
matches *every* sentence whose token range covers that line. The user's
Markdown is one long line per paragraph, so this is ambiguous almost
everywhere.

Reproduction (replica):

```
$ attr lineage "projects/ReSem -- .../draft.md" 40
error: locator is ambiguous      # exit 2
```

`draft.md` holds **728 sentence units across 122 prose lines** — six per line
on average. **59 of those 122 lines begin more than one sentence**, so the
line locator is ambiguous on roughly half of them; line 81 alone begins 46,
line 105 begins 31, line 51 begins 12. A single-sentence line still resolves
(`attr lineage … 42` works and prints a correct report, exit 0), so the
command is not dead — but the line locator is precisely the one a user reaches
for after reading `attr worklist` output, whose text form prints line ranges
as its only human-readable handle on a span. (The JSON form does carry
character `start`/`end` offsets, but `attr lineage` accepts only a line number
or a substring, so those offsets cannot be fed back in either.) As it stands,
about half of what `worklist` points at cannot be looked up with what
`worklist` gives you.

### D2 — sentence units fragment at every bucket change (**root cause of §4**)

`tokenizer._units` starts a new paragraph whenever
`previous.bucket != current.bucket`, and sentences are cut at paragraph
boundaries. A line mixing body prose, an inline `` ` `` comment, a draftnote
fence and a citation therefore shreds into micro-units. Line 81 of `draft.md`
produces 46 "sentences", including two-token units such as `` ` ? `` and
`Against both`.

Reproduction:

```python
from attribution.tokenizer import tokenize
doc = tokenize(open(".../draft.md").read())
len([u for u in doc.sentences if doc.tokens[u.start_token].line == 81])   # 46
```

Every §4 and §5 pathology follows from this: roots are minted over one
fragmentation and signals are measured over another.

### D3 — an agent copy of already-indexed prose mints no taint root

`LineageTracker._retaints` asks whether any token in the sentence has
`origin.commit == <this commit>`. When an agent writes a file whose sentence
is norm-identical to prose already in the global exact-unit index, every token
resolves to the *earlier* origin, that test is False, and no root is minted —
even though the agent authored those bytes into that path at that commit.

Real instance: **15 files in the vault carry agent tokens; 14 of them carry a
lineage record and one does not.**
`projects/ReSem -- .../paper-drafting/resem-059d3b8-uncommited-clean.md`
holds **1 783 Claude tokens (7.6 % of all agent tokens in the vault) and zero
descent records**, because it is a clean export of the draft and every unit
exact-matches. The token layer is right about it, so `attr audit` is
unaffected; the descent overlay is simply blind to it, and any later human
revision of that file can never be reported as descended.

Pinned as current behaviour in
`test_an_agent_copy_of_indexed_prose_mints_no_taint_root`.

### D4 — a freshly authored sentence reports `descended=True` at `max_signal=0.0`

A re-taint sets `frontiers = ((),)`. `is_broken(())` is vacuously False, so
`breakrule.resolve()` returns `(True, 0.0)`: the sentence the agent has *just
written* — the maximally descended case — renders with the same 0.000 signal
a barely-descended one would. This affects **312 of 872 records (36 %)**.

`attr worklist`'s `descended` tier and the viewer's overlay are gated behind
`_is_open_descent`, so nothing is mislabelled there, but the number is still
printed by `attr lineage` (`DESCENT: True 0.000`) and by
`attr report`'s `max_signal` column, where 0.000 reads as "almost gone".

Pinned in `test_an_empty_frontier_reports_descended_at_signal_zero`.

### D5 — the empty-frontier gate holds, but not for the stated reason (**no defect found**)

The Task 7 reviewer argued that a token-clean sentence with an empty frontier
cannot exist, because an empty frontier "necessarily coincides with
`agent_tokens > 0`". Tested rather than assumed, over hypothesis-generated
edit scripts and over the whole real corpus:

- real corpus: **0** of 872 records have an empty frontier and zero flagged
  tokens; **0** reach the open-descent gate at all;
- property test: no counterexample.

But the reviewer's reason is wrong, and the correction matters for anyone
touching the engine. An empty frontier requires a token whose `origin.commit`
is the observing known-agent commit. The engine mints such an origin in three
places: the provisional assignment in `_analyze_file` (agent = the observing
agent) and the two conflict branches in `_inherit_units` / `_inherit_partial`
(**agent = `unknown`**). So the count that closes the gate can be
`unknown_tokens`, not `agent_tokens` — the conflicting-history case is outside
the reviewer's phrasing. The test asserts the observable consequence
(`agent_tokens or unknown_tokens`), so an engine change that mints a
differently-agented origin at the observing commit fails there rather than
silently opening the gate.

### D6 — the worklist's third tier is empirically empty

`descended`-tier items on the real corpus: **0**. The tier requires a sentence
with no agent and no unknown token whose lineage still holds identity; with
96 % of the vault reading `unknown` at the token layer, the "no unknown token"
half of that condition is almost never satisfiable. The tier is reachable —
`test_worklist_ranks_agent_above_unknown_above_descended` drives the real
engine to it — but on this vault it will not fire, and the feature should be
judged as untested-in-production rather than working.

---

## 7. Ranked performance problems

> **Correction — read this first.** An earlier revision of this section ranked
> "descent signals recomputed for unchanged sentences, dominated by TER" as
> problem #1 and called it "the dominant term in the 4.1× cold regression".
> **Direct instrumentation contradicts that, and it has been withdrawn.** TER
> is 2.6 % of a cold replay and the descent overlay in its entirety is 2.0–3.6 %.
> The cold replay is dominated by `OriginEngine._inherit_units` at **79 %** —
> the global exact-unit matcher, whose **expensive algorithm is Phase 2's and
> is unchanged in approach** (Phase 3 did add per-token `parents` bookkeeping
> inside it; see item 1). And a Phase-2 engine run against the same 361-commit
> replica lands at **1052.7 s**, inside Phase 3's own 600.3 – 1106.9 s spread
> for the same workload, so there is no *measurable* Phase-3 cold regression:
> the 3–4× against the recorded 189 s baseline is 90 commits of corpus growth.
> The corrected ranking is below. The top three costs are all Phase-2
> algorithms.

### Where the time actually goes

Cold replay, per-function wall clock (`/tmp/poc-out/eng.log`; 1106.9 s total on
a contended run — the machine was giving the process ~40 % of a core, so read
the **shares**, not the absolute seconds):

| | calls | seconds | share |
|---|---|---|---|
| `_analyze_file` (everything below except `observe`) | 586 | 1032.3 | 93.3 % |
| ⤷ `_inherit_units` | 612 | 874.6 | **79.0 %** |
| ⤷⤷ `_consume_previous_unit` (nested inside it) | 73 516 | 80.5 | 7.3 % |
| ⤷ `tokenize` | 586 | 137.4 | 12.4 % |
| ⤷ `span_index.add` | 586 | 19.4 | 1.8 % |
| ⤷ `_inherit_partial` | 306 | 4.5 | 0.4 % |
| ⤷ `span_index.matches` | 1 518 | 3.6 | 0.3 % |
| ⤷ `_publish` | 586 | 2.1 | 0.2 % |
| ⤷ `_inherit_local` | 306 | 0.8 | 0.1 % |
| **`LineageTracker.observe` — the descent overlay proper** | 586 | 22.6 | **2.0 %** |

That last row is *most* of Phase 3's replay cost, not all of it: Phase 3 also
writes a `parents` entry per token inside `_inherit_units` and `_inherit_local`,
and that work is counted in their rows, not in `observe`'s. It is a flat array
write per token with no search in it, so it cannot plausibly be large next to
the candidate scan it sits beside — but it is not separately measured here, and
"2.0 %" is the overlay proper rather than a Phase-3 total.

`_inherit_units` minus its nested `_consume_previous_unit` is **794 s, 71.7 %
of the replay**, spent in the exact-unit candidate scan and origin assignment.

The overlay's own share is corroborated by a second, cleaner run
(`/tmp/poc-out/ter.log`, 600.3 s total, only the descent functions wrapped):
`observe` 21.5 s = **3.6 %**; `edit_similarity` 15.6 s = **2.6 %** over 33 968
calls, of which **29 352 (86 %) short-circuit on `current_norms == root_norms`
and never run TER's dynamic program at all**. The redundant-TER theory was
wrong twice over: the calls are cheap *and* they are a rounding error.

Warm path, measured separately:

| | seconds |
|---|---|
| `build_cache_key` | 0.01 |
| `LedgerReader.events` (360 events) | 0.65 |
| `OriginEngine._current_sources` — re-tokenise all 278 surviving files to validate the cache | **46.54** |
| `GraphStore.store.load` (under memory pressure) | 88.96 |
| ⤷ of which `AnalysisResult.to_json()` for the integrity digest | **52.53** |

Report-layer commands, against an already-loaded graph, are **not** the
problem: `audit --all` 1.96 s, `audit <file>` 0.03 s, `stats` 0.54 s,
`worklist <file>` 0.09 s, `worklist --all` 6.48 s, `report --by paragraph`
0.15 s, `view <file>` 0.28 s — against whole-CLI warm times of 61.2 s
(`audit <file>`), 64.8 s (`audit --all`), 72.1 s (`report`), 72.7 s
(`worklist`), 78.7 s (`lineage`), 79.1 s (`view`). Essentially all of a warm
command is spent getting the graph into memory.

### Wrong algorithm — fix these first

1. **`OriginEngine._inherit_units` is the cold rebuild.** 79 % of the replay;
   794 s of that outside `_consume_previous_unit`, in the loop that pulls
   `exact_index[(kind, norm_hash)]`, filters the bucket by full norm equality,
   and then builds `origins` per token offset across every surviving candidate.
   `_publish` appends a candidate for **every unit of every file at every
   snapshot** and never dedupes, so the bucket a lookup must scan grows with
   the number of times that text has ever been published — i.e. the per-unit
   cost rises with history, which is why the replay is superlinear in commit
   count. *(The 79 % is measured; that unbounded bucket growth is the code
   path it sits in and is the first thing the performance pass should confirm
   with a bucket-size histogram — my attempt to instrument that in this pass
   did not bind correctly and I have not counted it.)*

   The expensive algorithm here is Phase 2's and is unchanged in approach, so
   attacking it is not undoing Phase-3 work. Phase 3 is not *absent* from this
   function, though: it added a `parents` parameter and a per-token
   `parents[index] = selected.start_token + offset` write beside the existing
   origin-assignment loop, so a small part of the 79 % is Phase-3 bookkeeping.
   Flat array writes, no search — but the honest statement is "Phase 2's
   algorithm, lightly amended by Phase 3", not "untouched".
   **Nothing else on this list is worth doing first.**

2. **Every warm read re-tokenises all 278 surviving files to validate the
   cache — 46.54 s, measured standalone.** `_cache_matches_events` calls
   `_current_sources`, which tokenizes each surviving path so it can compare
   tokens and units against the cached ones. The cache already *stores* those
   tokens and units; validation re-derives from source exactly what it is
   checking. At 61–79 s per warm command this is 60–75 % of every report the
   author runs. Fix: validate against cheap content hashes per path, or trust
   the ledger tip and source-hash key that `build_cache_key` already computes.

3. **The cache integrity digest re-serialises the entire graph on every read
   and every write.** `GraphStore._load_verified` ends with
   `_payload_digest(result)` → `AnalysisResult.to_json()` → `asdict()` over
   819 039 attributed tokens: **52.53 s of an 88.96 s `store.load`**. Fix:
   digest incrementally as rows are read, or hash the stored row bytes rather
   than a reconstructed Python object graph.

4. **`_consume_previous_unit` scans every unit of the previous snapshot for
   each unit of the current one** — 73 516 calls, 80.5 s, 7.3 % of the replay,
   and quadratic in units per file. Phase-2 code; Phase 3 only changed its
   return value from `None` to the matched `Unit`.

5. **`reports._lineage_by_sentence` is rebuilt per file inside `worklist`'s and
   the viewer's loops** — it scans all `result.lineages` once per file,
   O(files × lineages) = 278 × 872 here. Cheap in absolute terms today (inside
   the 6.48 s `worklist --all`), but it scales with the product and should be a
   single group-by hoisted out of the loop.

6. **`reports._sentence_indices` is O(sentences) per unit, hence O(S²) per
   file.** Same story: not visible yet at 53 980 sentences over 278 files, but
   it is inside `attr report --by paragraph` and `attr view` and is trivially
   fixable with a bisect over sentence start offsets.

7. **`TaintRoot.norms` duplicates the full normalised sentence, once per root
   per sentence, and `AncestorRef.norms` again per superseded root.** The only
   Phase-3 item on this list, and it is *not* a problem yet: the whole
   `lineages` table is 0.51 MiB. Worth interning the norm blobs, or storing a
   `(path, commit, sentence index)` reference and reconstructing on demand,
   before the overlay covers more than 1.6 % of the corpus. Listed so it is not
   rediscovered as a surprise later.

### Large corpus — inherent, or needs a different design

8. **Full replay from the baseline on every cache miss, and the ledger is
   growing fast.** 360 events, each re-tokenising and re-attributing every
   file it touches, with the global exact-unit and span indices growing
   monotonically — so cost is superlinear in commit count, not linear. The
   ledger was initialised at 2026-08-17 16:12 and reached 361 commits in about
   22 hours, at 30–90 commits per working hour. At that rate it passes a
   thousand commits within a few days of drafting. Incremental cache extension
   is already deferred to the performance pass; this is the item that makes it
   necessary rather than nice.

9. **The whole graph is materialised in memory.** 1.37 GB peak RSS for a cold
   rebuild on a 278-file vault, on a machine that was already 13/15.7 GB
   committed. This is a size problem, not a correctness one, but it is close
   to the ceiling on the user's actual hardware.

10. **96 % of the corpus is `unknown`.** Not a Palimpsest defect — it is the
   pre-baseline history — but it means every span-matching structure carries
   780 000 tokens whose origin can never be resolved. If the baseline could be
   excluded from the span index the constant factor would drop sharply.

---

## 8. Verification

```
$ cd scripts && PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/attribution -q
247 passed in 37.55s                      # 232 baseline + 15 new

$ uv run ruff check attribution tests/attribution
All checks passed!

$ PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests -q --tb=short
1 failed, 401 passed in 42.28s
# the single failure is the pre-existing authorised one,
# tests/test_template_lib.py::test_extract_field_raw_wikilink_with_hash
```

`attr audit` semantics are unchanged: `audit()` and `AuditReport` are
byte-identical to their Phase-2 versions, and
`test_audit_exit_codes_and_shape_are_unchanged_by_phase_three` pins the exit
codes and the JSON key set.

The rendered HTML view of the ReSem draft is at `/tmp/palimpsest-poc-view.html`
(614 745 bytes, self-contained, rendered in 0.28 s from the loaded graph).

---

## 9. What to do next, in order

1. **Fix sentence identity (D2).** Nothing downstream — thresholds,
   calibration, the break rule's credibility — is worth touching until a
   "sentence" survives a revision as the same unit. At minimum, stop cutting
   sentences at bucket boundaries.
2. **Fix taint-root granularity.** Root the lineage on the tokens the agent
   actually authored, not on the whole sentence containing them; that is the
   10 % false-positive class in §5.
3. **Then** performance items 1–3 of §7 — `_inherit_units` for cold rebuilds,
   `_current_sources` and the integrity digest for warm reads. All three are
   Phase-2 algorithms (item 1 lightly amended by Phase 3's `parents`
   bookkeeping); none of them is the descent overlay, which costs 2–3.6 % of a
   replay and 0.5 MiB of cache.
4. **Then** consider `attr calibrate`. Not before.
5. Fix D1 (make a line locator resolve to all sentences on that line, or
   report them and ask) — it is a small change and it is the difference
   between `attr lineage` being usable and not.
