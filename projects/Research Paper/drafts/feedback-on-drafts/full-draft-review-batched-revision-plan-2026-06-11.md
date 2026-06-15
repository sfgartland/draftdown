# Full-Draft Review — Batched Revision Plan

> **_Updated 2026-06-12 (batch status + section-number map):_** _Batches **A** (§1.2 architecture; A1/A2 done, A3 deferred), **B** (§2.2 method/Derrida; B1 materialist-wager, B2 boundary division-of-labour, B3 Foucault doublet footnote all applied — see git log fac4ff4 "Foucault doublet fn" and 872af72 "§2.2 Derrida rework"; B4/B5 deferred), **C** (§2.3→§3 drafting; all C items except C1 step-5 deployed with inline REVIEW footnotes, per the draftnote-changelog), and **D** (D1/D2 applied) are DONE. The §0 aporia / dead-interval-becomes-live master formulation (§1) is deployed in §3.2. Remaining: the deferred items in §6 and the whose-synthesis question (still open; gates §4's final revision). Section-number note: §2.3 was merged into §3 after this plan was written — read "§2.3" here as §3.1 / the §3 opening, and the §2.3→§3 seam as internal to §3._

_Created 2026-06-11. Source: full-draft review (Claude session "overview"), conducted after the §2.2 overhaul. Companion to `section-2-3-object-system-collapse-2026-06-08.md` and `section-3-4-conceptual-deployment-and-methodology-enactment-2026-06-08.md`. Items are batched by the source-context an LLM session would need loaded, so each batch can be one conversation without re-paying context._

---

## 0. Already applied (2026-06-11)

- **OSI footnote corrected** (working draft, `[^OSI-model-imagination]`): de jure ISO standard lost to de facto running code; Clark "rough consensus and running code" quote added with TODO-verify. Remaining: bib entry + wording verification.
- **§3 mapping draftnote added**: protocol-features ↔ memory-structure mapping (addressability ↔ recognizability; content-agnosticism ↔ arbitrary inscription; decentralization ↔ no central synthesizer), to be deployed in §3.

---

## 1. The unifying formulation: the dead interval becomes live

Several review items converge on one structural figure, worth holding as a candidate master formulation for the paper:

In classical writing, the interval between two acts of reading is _dead time_ — the inscription is inert, and this inertness (the inorganicity of the matter) is what guarantees return-to-the-same. Difference arises only in the _act_ of repetition, which always passes through a who. With distributed recursivity, the interval becomes _live_: machine-to-machine recomposition runs between inscription and reactivation. This single displacement generates:

- **the §0 aporia** (instability of the inscription — because iteration no longer waits for a who);
- **the transductivity tension** (who-less iterations — resolved by relocating the who to the _edges_ of the loop: inscription and reactivation);
- **the `[^inorganic-matter]` footnote tension** (matter defined as dead/unchanging vs. the internet as self-acting matter);
- **hyper-textuality itself** (consciousness iterates what was already iterated in the who-less interval).

The aporia is thus the _experiential symptom_ of the restructured transductive relation. Deploy this convergence explicitly rather than fixing each symptom separately.

---

## 2. Batch A — §1.2 technical architecture — **DONE 2026-06-11** (except A3, deferred)

_Context needed: §1.2 only, plus Tanenbaum/Abbate locators. No philosophy sources._

- **A1. ✓ Endpoint / end-to-end fix (review #5).** §1.2 close rewritten: (i) computational endpoints made constitutive of the configuration (host-to-host stack, @cerf1974protocol — verify); (ii) the stronger claim made: the fabric's content-indifference is the _condition_ of unrestricted recursivity at the edges. New `[^end-to-end]` footnote: Saltzer/Reed/Clark 1984 end-to-end argument (verify paraphrase + DOI) + Tanenbaum p. 460 "end-to-end connectivity model" (locator from own extraction).
- **A2. ✓ OSI footnote follow-through:** Clark quote wording verified (IETF-24 plenary slides, July 1992, MIT CSAIL archive); @clark1992crystal and @russell2006rough (the OSI–TCP/IP standards war, IEEE Annals 2006) added to bib and cited in the footnote. Russell cited from title/abstract — skim before submission. Optional remaining: Tanenbaum ch. 1 locator for OSI-as-reference-model.
- **A3. (deferred)** Packet-switching history precision: Donald Davies / NPL co-invention; "American defense industry laboratories" is loose.

---

## 3. Batch B — §2.2 method / Derrida (the decision batch; blocks §2.3's upshot)

_Context needed: §2.2 full text, Derrida (Grammatology, Echographies, Origin of Geometry intro), Gasché, Beardsworth, TT1/TT2 passages already cited._

- **B1. Argue the materialist answer instead of stipulating it (review #1).** Two arguments available, to be combined:
  - _Parsimony argument:_ the trace is never given except through its material representatives (Derrida concedes arche-writing is accessible only through writing); a trace exceeding its differentiations is therefore unverifiable from within the system — an idle wheel in any actual analysis.
  - _Transcendental-persistence argument (matter as proto-memory):_ whatever functions as a condition of return-to-the-same must persist; persistence-in-space is matter's classical determination; hence the conditions of iterability are eo ipso material. Kantian anchor: the First Analogy — time itself cannot be perceived, so all time-determination presupposes the permanent in perception (cf. also the Refutation of Idealism: the permanent must be outside me). **Verify Kant wording/locators before citing (B225ff).** Caution: Kant's "permanent" is substance as schema, not empirical matter — handle with a light touch, possibly a footnote. The dialectical twist (the internet _persists by activity_ — dynamic, quasi-metabolic stability rather than inert permanence) is NOT for §2.2; save it for §3, where it feeds the aporia resolution and the "network maintains itself only in continuous activity" point. Connects to the standalone post-Kantian-materialism note in the vault.
  - _Decision required:_ methodological vs. ontological materialism. The methodological reading (the analysis must assume the trace is nothing-but-its-differentiations to proceed) harmonizes with the epoché's as-if structure and is what the paper has _earned_; the ontological reading is the larger ambition. Recommendation: commit to the methodological version in the paper's text, let the persistence argument gesture at the ontological one in a footnote.
- **B2. Boundary-status decision (review #2).** §2.2 currently slides between "the boundary is a methodological as-if" (¶ at the close) and "an epoch is a retroactive accomplishment" (epokhal redoubling ¶ — retroactive ≠ unreal; Stiegler holds this). Adopt the division of labor: **concretion supplies internal consistency** (there is something coherent there to bracket — §2.3's job), **epoché supplies delimitation** (where the analysis draws the edge — §2.2's job). Consistency-without-a-self-announcing-edge is exactly what a concretized whole embedded in a jointless system of differentiations would look like. Edit the §2.2 close so the hand-off to §2.3 states this explicitly; then §2.2 and §2.3 lock together instead of colliding.
- **B3. Foucault doublet footnote (cheap, same context).** At "empirico-transcendental conundrum" (§2 intro): acknowledge the echo of the empirico-transcendental doublet (_The Order of Things_); Foucault diagnosed the doublet as the instability of "man"; Stiegler relocates the doublet into the technical object — arguably why it stops being a pathology. ~3 lines.
- **B4. (deferred, same context when ready)** Redoubling-vindication of the bracketing (review potential #1): §1.2 documents the suspension, §1.1 the appropriation — the paper's two-pronged delimitation already enacts the doubly epokhal redoubling, giving a non-circular criterion for why "the internet" is a legitimate bracket. Replaces/supplements the pragmatist circle in `[^productive-epoche]`. Needs reflection first (user-flagged).
- **B5. (deferred)** Soften "Derrida ... never owed an account of how one is delimited"; or enrich via the parergon (_The Truth in Painting_).

---

## 4. Batch C — §2.3–§3 drafting (the big batch; the writing front)

_Status 2026-06-11 (later session): initial §3 draft written into the working draft (two subsections; all C items except C1 step 5 deployed, marked with inline REVIEW footnotes). C1 step 5 remains blocked on the whose-synthesis decision. Outstanding verifications flagged inline: Simondon Part I (edge-displacement), AS locators (automatic protention, Rouvroy/Berns, p. 103), Hui 2016 + R&C characterizations, SEC p. 8 organon quote, Verbeek + Wellner locators, BGP/CDN technical citation. Hui entries not yet in repaper-bibliography.bib._

_Context needed: Simondon (Mode of Existence), §2.3 plan (`section-2-3-object-system-collapse-2026-06-08.md`), Stiegler Automatic Society, §3/§4 deployment plan, working draft §§0–2._

- **C1. The who-less iteration move (review #3) — the recipe:**
  1. _§2.2: no change._ The restructuring is a discovery about the internet, not a methodological premise; raising it as an objection in §3 is properly placed and more forceful.
  2. _§2.3 (plant the anchor):_ when expositing the object/ensemble distinction, include Simondon's displacement of the human: with the industrial machine, the human ceases to be the technical individual (tool-bearer) and becomes organizer/operator of ensembles — displaced to the _edges_ of the machinic process. **Verify against Mode of Existence Part I before citing.** This plants the edge-displacement figure in the Simondonian register before §3 needs it. 1–2 sentences only.
  3. _§3 (the move):_ after establishing DR as machine-to-machine recomposition, pose the transductivity objection explicitly: doesn't a who-less iteration breach the method? Answer: the transductive relation binds the poles of the _relation_, not every event within it; the who is restructured to the edges of the loop — inscription (the data is data _of_ experience) and reactivation (the recomposition's outputs exist _for_ uptake). The machinic interval between the edges is now live rather than dead — and this liveness is what generated the §0 aporia (close the loop explicitly).
  4. _§3 (positioning):_ Stiegler's _Automatic Society_ treats the same displacement diagnostically — automatic protention, algorithmic governmentality (via Rouvroy/Berns), automation outpacing noetic appropriation, i.e. the second (appropriative) moment of the epokhal redoubling failing to keep pace. **Verify AS locators before citing.** The paper's structural-not-diagnostic commitment (§0) positions against this: where Stiegler reads the who-at-the-edges as a short-circuit of individuation, this paper reads it as a restructuring of the transductive relation — also serving the avoid-technopessimism note in §0.
  5. _§4 (transcendental cash-out):_ second-degree iterability restated as: consciousness's iteration now operates on a field already iterated in the who-less interval. (Interacts with the deferred whose-synthesis decision, D-defer below — settle that first.)
- **C2. Object/system collapse ↔ who-less iteration tie-in (user's explorative point — endorsed).** A discrete technical object is inert between uses: it can only be iterated by a who. An object that has internalized its system has internal activity: its parts iterate one another. Self-iteration is therefore the _mnemonic face of the object/system collapse_ — §2.3's collapse and §3's who-displacement are the same restructuring seen in the Simondonian and Stieglerian registers respectively. In Simondon's ensemble, coordination between objects ran through the human (the organizer); when the ensemble concretizes into a system-sized object, that coordinating activity is internalized — which is exactly what "the system iterates itself" means. Deploy as ~1 paragraph at the §2.3→§3 seam (which also needs the corrected DR/HT announcement per the §2.2 draftnote). _Caution: keep to one paragraph; this can balloon._
- **C3. Boundary enactment (B2's other half):** §2.3's upshot ("the internet is a singular global thing") must be phrased as _internal consistency_, not as discovery of the boundary — the §2.3 plan's move 5 needs this adjustment when drafted.
- **C4. Hui footnote upgrade:** position against _Recursivity and Contingency_ (organological recursivity) as well as _On the Existence of Digital Objects_ — near-obligatory for a paper whose central concept is recursivity. The existing §2.3-plan Hui footnote covers only the latter.
- **C5. Archive-behind-search-field redeployment (review potential #3):** against the stable-archives objection (Internet Archive, version control, DOIs): even stable inscriptions are _accessed_ through recompositional mediation (search, ranking, caching, feeds) — recomposition is the mode of access, hence transcendentally relevant regardless of storage stability. Deploy in §3 (or compactly in §0).
- **C6. Mapping deployment:** per the new §3 draftnote (protocol features ↔ memory structure).

---

## 5. Batch D — small standalone edits (no heavy context; slot anywhere) — **DONE 2026-06-11** (both items applied, marked REVIEW in the draft)

- **D1. Triad labels as register-markers (§2 intro, "three faces of genesis" ¶).** The labels (historical / transcendental / material genesis) read as exclusive natures re-install the empirical/transcendental partition the paper opposes — §2.1 itself cites epiphylogenesis as "a transcendental concept," TR is also material, concretion also historical. Fix: one clause marking the labels as the _register at which each grasps the one operation_, not three kinds of genesis.
- **D2. `[^inorganic-matter]` footnote forward-reference.** The dead/unchanging definition is precisely what the internet suspends; add a forward-pointer to the aporia (§0) and its resolution (§3) instead of asserting the definition unconditionally. Connects to §1 of this plan (dead interval becomes live).

---

## 6. Deferred (user-flagged; needs reflection before action)

- **Whose synthesis is HT? (review #6)** — consciousness's conditioned synthesis (§1.1's formulation) vs. genuinely distributed synthesis (§4's title; would require engaging Kantian synthesis-without-apperceptive-unity). _Must be settled before §4 drafting; also settles where C1 step 5 lands._ The "alternative close" draftnote paragraph (DR/HT ≠ what/who poles) must land somewhere in the final text regardless.
- **Redoubling vindication** (B4) — Batch B context when ready.
- **"Essentializing" reframe** in §1.1 (level-preceding-differentiation vs. après-coup tension).
- **Parergon enrichment** (B5).
- **Packet-switching history precision** (A3).
- **Spear paragraph level-muddle** in §2.1 (genetic vs. epigenetic inscription).

---

## 7. Priority ordering

1. **Batch B decisions (B1, B2)** — they repair §2.2's two standing weaknesses and B2 is a precondition for phrasing §2.3's upshot correctly.
2. **Batch C** — §2.3 is the next undrafted section; C1–C3 shape its drafting directly.
3. **Batch A** — quick, fixes a live technical error (§1.2 close); can be a short session any time.
4. **Whose-synthesis reflection** — before §4 drafting begins.
