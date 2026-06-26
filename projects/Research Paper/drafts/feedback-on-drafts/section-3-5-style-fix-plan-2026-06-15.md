# §3–5 Style Fix-Plan (2026-06-15)

_Companion to the §3–5 revision report. Maps each problem found in the review to (a) the infrastructure change that prevents recurrence and (b) the targeted manual edit. No draft edits applied yet — this is the plan._

## 0. The reframe that changes everything: there is no word emergency

The §3–5 plan and report were driven by a word crisis. It is over. `wordcount_toc.py` puts the whole draft at **11,745 words** (body + named footnotes) — under the 12,000 target, with §0–2 **not yet trimmed**. The report also undercounted: it logged §3.2 at ~1,303 when it is actually **1,667**; §3–5 is ~4,734, essentially at the plan target, not 700 words under.

**Consequence:** the binding constraint is now quality, not length. The fixes below may *add* words. Stop cutting §3–5.

## 1. Infrastructure changes (done this session)

- **`styleguide-prompt.md` rewritten** around four named registers (sustained-complex / patient-build / lyrical-concrete / punchy-declarative), with exemplars from the corpus (Husserl, Hegel, RePaper) and classical masters (Pippin, Merleau-Ponty's _Signs_ Preface, Latour's _Reassembling the Social_ — all verified verbatim from PDFs on disk). New "anti-tic" negative constraints cap the antithesis and the snap-landing. A second `<example_bad>` block names the *new* failure mode (over-revised monotony) using altered §3-5 sentences. Revision protocol now includes a tic-audit and register-audit step.
- **`style_arbiter.py` retuned.** Root cause of the monotony: the old `_is_improvement` rewarded *lower* mean sentence length and *more* short sentences/paragraphs without bound — it literally optimized toward the punchy/choppy result. Now brevity is neutral; range (variance + the long-register counts) is rewarded; and four new detectors are defects-to-minimize: **antithesis density**, **em-dash density**, **opener repetition**, **longest short-run**, plus **snap-landing count** and **short-share**. Running it on §3-5 now flags antithesis 7.2/1k (target ≲5) and em-dash 19.9/1k — i.e. it reproduces the review's diagnosis mechanically.

## 2. Per-spot edit plan (priority order)

| # | Spot | Problem | Edit | Adds/cuts |
|---|------|---------|------|-----------|
| 1 | §5 text consequence, **L408** | Deepest/most original claim, thinnest paragraph; Romele a bare stub | Expand ~40–60 words; give the "text-as-given is a hypostatisation of a sign-process" claim one worked beat; supply the Romele locator (per `other-traditions-positioning.md` §5.2) or cut the stub | +50 |
| 2 | §3.2 ¶3, **L332** | Inert-mark thesis wobbles: "transcoding, moderation, summarization" *alter* content, straining "the mark stays inert" | Decide and state: treat the inert "mark" as the stored bitstream *at any instant* (always inert even when overwritten) → content-transformation is just more recomposition. Make the escape explicit instead of gesturing | ±0 |
| 3 | §3.1 ¶6, **L314** | Nine argumentative moves in one airless paragraph (over-compression) | Split into two paragraphs; give decision-9 (content-agnosticism *is* the condition of mnemonic concretion) its own 2 sentences; insert one short breath. Register B (patient build) | +40 |
| 4 | §3 intro, **L295** | Admits "this remains cryptic at this stage" — compression left a gap | Either pay off "iterability takes on the dynamic of concretion" in plain terms, or drop the apology and let §3.1 carry it | ±0 |
| 5 | §3.2 close, **L344** | Regression: cut the styleguide-preferred clause ("what is alive is not the mark but the network's operation upon it") for the opaque "The individual acts; its elements stay dead." | Restore the clearer clause; keep one snap, not two | +10 |
| 6 | §3.1→§3.2 seam, **L327** | Simondon→Derrida gear-shift bridged but not eased (self-flagged) | Add one Register-C sentence easing "associated milieu" → "mark/interval"; this is also where §0–2's §2.1 mark/interval seed must land first | +20 |
| 7 | §4 grammè ¶, **L379** | Six equal-length sentences, no break (self-flagged, rhythmically flat) | Break one long sentence; add one short declarative; vary an opener | ±0 |
| 8 | §4→§5 bridge, **L402** | Announces ("The consequences that follow return to…") rather than enacts (self-flagged) | Re-cast as an enacted turn, not a signpost | ±0 |
| 9 | §5 "we", **L406** | ~70 words, thinnest consequence (self-flagged) | Take ~15 words back | +15 |
| 10 | §4 2nd-degree, **L369/L373** | "Second-degree iterability" defined empirically (§3.2) then transcendentally (§4) without marking the continuity | One clause in §4 noting it reads the same operation at the conditioning register | +15 |

Net ≈ +200 words — comfortably inside the budget headroom from §0.

## 3. Global de-tic pass (do once, across §3–5)

Driven by the new arbiter metrics, not by feel:

- **Antithesis (39 instances, 7.2/1k → target ≲5/1k):** convert ~a third of the "not X but Y" / "X, not Y" constructions to direct assertion. Keep the ones where the opposition is genuinely load-bearing (e.g. the relocation-of-deadness); flatten the incidental ones.
- **Snap-landings (12 paragraphs):** keep the best (e.g. "The archive sits behind a search field."); convert ~half to a longer trailing close so the device stays rare.
- **Openers:** "The" opens 30% of sentences — vary with subordinate clauses, participles, images.
- **Em-dashes (19.9/1k):** this is a whole-draft trait, not §3-5-specific — lower priority, but where a paragraph has 3+ dash-pairs, convert one.

## 4. Voice target

§0–1 (café, runner) breathes; §3–5 hammers. The discontinuity is an artifact of revising §3–5 to an aggressive budget. **Relax §3–5 toward §0–1, not the reverse** — §0–1 is the better voice, and the budget now allows it. When the §0–2 pass runs, match the two halves at the §0–1 register.

## 5. Cross-referencing & signposting (added 2026-06-15)

The densest tendency of all: **62 in-text §-cross-references** in §3–5 (~14/1k) plus several explicit signposts ("the question this section must answer is…", "what this conditions is the task of §4"). Two habits: (i) *bookkeeping* cross-refs that map the argument instead of making it; (ii) *signposting* that narrates the move rather than enacting it. Now wired into the arbiter (`crossref_density` target ≲8/1k; `signpost_total` ≲3) and the style guide.

## 6. Implementation status (2026-06-15)

**Done (style only — substance left to the author):**
- Cross-ref/signpost pass: 21 edits across §3–5. **§-refs 62 → 43 (11.4 → 8.0/1k, on target); signposts 5 → 3.** Load-bearing recalls kept; bookkeeping tags dropped or restated.
- Spot 4: dropped the "this remains cryptic" apology (§3 intro).
- Spot 5: restored the styleguide-endorsed §3.2 close clause ("what is alive is not the mark but the network's operation upon it"); cut the opaque "The individual acts; its elements stay dead."
- Spot 8: §4→§5 bridge re-cast to enact, not announce.

**Deferred — substantive (author's call; propose, don't rewrite):**
- Spot 1 (expand §5 text-consequence + Romele locator) — adds philosophical content.
- Spot 2 (inert-mark vs content-transformation resolution) — a philosophical commitment.

**Deferred — stylistic, pending go-ahead (rewrites more sentences):**
- Antithesis thinning (still 40 / 7.4/1k) and snap-landing variation (12).
- Structural spots 3 (split §3.1 ¶6), 6 (ease §3.1→§3.2 gear-shift), 7 (§4 grammè rhythm).
- Cross-seam fixes that depend on the unwritten §0–2 (§2.1 mark/interval seed; §2.2 "operationalize" root).
