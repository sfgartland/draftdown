# Revision Plan — §3 Distributed recursivity

**Date:** 2026-06-16
**Source:** inline `` `?` `` comments in `working-draft-repaper.md` (the comments are the source of truth; this plan only triages them)
**Scope:** §3 intro, §3.1 Concretion, §3.2 Distributed recursivity. Issues in §0–§2 (see the two earlier plans) and §4–§5 are out of scope here.
**Note on line numbers:** current as of this draft (§3 intro ~283–296, §3.1 ~298–324, §3.2 ~326–381); within-line edits don't shift them, later additions will. Each item carries a short anchor phrase as backup.

## Legend
- ☐ open — not yet addressed
- ⏸ bracketed — deferred by your explicit decision (larger argumentative revision)
- ⌛ deferred — an in-draft `? DEFERRED` note has been placed
- 💡 recommendation given — advisory text ready, awaiting your go
- ✅ handled this session (listed for record only)

---

## Already handled (per in-draft draftnotes)
- ✅ §3 intro L295 — convergence recast **deployed 2026-06-15**: the §3 intro now answers §2.2's hand-off as the convergence of the mnemonic and material geneses (dyad); iterability turns self-operative, concretion turns mnemonic. (Still flagged for clarity below — deployed ≠ settled.)
- *No inline `? HANDLED` markers in §3 — unlike §2.2, nothing here is closed yet.*

---

## Assessment — are the comments valid, and what I'd do
*My reading of the comment-set as a whole, recorded here so the triage below has a rationale behind it.*

**Overall verdict — and how §3 differs from §2.** The comments are valid, but they are a *different kind* of comment than §2's. In §2 the dominant note was "this is right but too dense / compressed" — sentence-level work on settled content. In §3 the dominant note is "**this paragraph does not stand on its own**" / "material for a proper argument I haven't written yet." That phrase, or a paraphrase of it, recurs at L340, L353, L355, L357, and is stated outright at L359: *"this section lacks a proper discussion of DR, which is what needs to be added."* The strategic consequence is important and it inverts the §2 advice: **do not polish §3.2 paragraph-by-paragraph yet.** A large share of the local clarity flags are downstream of a missing structural spine; fix the spine and they transform or vanish. The single most useful thing here is the refactor, not the line-edits.

### The central problem: §3.2 has no consolidated exposition of distributed recursivity

This is the section's load-bearing defect and your L359 comment names it exactly. I checked where DR is actually defined: the nearest thing is one sentence at L338 ("Distributed recursivity names this self-operative iterability in its concrete working") — brief, and arriving well into §3.2. Everything DR *is* is scattered across paragraphs that each carry one piece: the mark/interval distinction (L334), iterability-without-a-who via Derrida (L336), self-operative iterability (L338), the three features as its conditions (L342), the transductivity objection (L349), the archive objection (L353), process-stability as the aporia's answer (L355), the grid contrast (L357). The pieces are all present and several are strong — but they are never assembled into "here is what distributed recursivity *is*, and here is the argument that the internet exhibits it." The concept is, ironically, distributed across the section without ever being recursively gathered.

What I'd do: build a **single consolidated DR exposition** early in §3.2 — define it (self-operative iterability realized as recurrent causality operating on determinate marks across a live interval), then run the argument once and cleanly (mark/interval → iterability can function without a who, per Derrida → §3.1's recurrent causality is what makes the interval live → *process-stability* is how a self-rewriting system can still be memory, which answers the aporia). Then the remaining paragraphs become *defenses and elaborations arranged around it* (the transductivity objection, the archive objection, the Stiegler-diagnostic bracketing) rather than free-floating fragments. This is one decision that resolves roughly six of the local comments at once, which is why it leads the cross-cutting list.

### Build the exposition out of what already works

The refactor is not a rewrite from zero. Your own affirmations point at the load-bearing material: **L336 ("really smooth and good argumentation here" / "this concluding sentence was really good") is the Derrida-iterability core**, and **L314 ("this rebuttal was really good") is the Hui rebuttal** that secures individuation-belongs-to-the-network. Those two passages are the strongest in the section and should *anchor* the new exposition — the DR definition can be built directly onto the L336 material, and §3.1 can close into it via the Hui rebuttal. The "doesn't stand on its own" paragraphs (process-stability L355, grid contrast L357, archive objection L353) then slot in as the consequences and defenses of that core.

### §3.1 is muddy at the paragraph level — the content is right, the order isn't

Four comments (L302, L304, L310, L316) say the same thing in different words: the paragraphs "circle around" their point rather than stating it. The exposition wants a visible skeleton: (1) concretion = individuation through functional integration; (2) the associated milieu and *recurrent causality*, defined cleanly on first use — note L306 reports recurrent causality reads as *undefined* even though it is introduced at L302, which means the introduction isn't landing *as* a definition; (3) the typology (element / individual / ensemble); (4) the human as the pre-industrial associated milieu, and the displacement the machine begins; (5) the internet breaking the typology open (the quasi-object). Several local flags — L300's "out of the blue," L304's "what typology?", L310's "restructure to focus" — are all this one problem. Do the reorganization before the line-edits.

### The framing thread — settle it, because it organizes both subsections

You flag Stiegler's "two-part question" twice (L314, L316) and note it was never introduced, so it currently reads as a dangling device. Two clean options, and I'd lean the opposite way from your tentative preference:
- **(a, simpler)** Drop "two-part question" as a named device; let Stiegler's question stand as a question the paper answers in the Hui rebuttal. Lowest effort, good local flow — your stated lean.
- **(b, stronger)** Make Stiegler's two questions the **spine of §3**: open §3.1 on Simondon, formulate the two questions ("can the technical system be apprehended as an object tending toward concretization?" and "what is the third milieu engendered by contemporary technics?"), let §3.1 answer the first and §4 answer the second. This is more work, but it simultaneously fixes the framing *and* supplies the "general argumentative structure" you ask for at L304, and it closes a satisfying circle. If you are doing the DR refactor anyway, (b) is the higher-value choice; (a) is the safe fallback if scope tightens.

### The park-to-draftnote pattern is healthy — batch it first

You flag at least four units for parking: the concretion-boundary/power-grid paragraph + its two footnotes (L318), the late-Stiegler diagnostic paragraph + footnote (L351), the post-phenomenology tail into the Verbeek footnote (L349), and the Hui-recursivity footnote (L377). This is good editorial instinct — they are scaffolding, not argument. I'd **park them as a batch *before* attempting the refactor**, so that what remains on the page is the section's actual spine and you can see what the DR exposition has to cover. Parking is reversible; keep each in a clearly-labelled draftnote with a one-line "why parked."

### The one genuinely deep flag — and it's not a prose issue (L374)

The footnote reflection at L374 is the most intellectually serious comment in the section: is there something *Hegelian* in Simondon's recurrent causality (externalization-and-return), or is it strictly non-Hegelian because recurrent (not recursive) causality never attains a unity — and does this tension between the Derridean toolbox and the Simondonian account warrant **renaming "distributed recursivity"**? This is real and it touches your central term. It cannot be settled by editing; it needs a deliberate think. I'd **bracket it for the larger argumentative revision** but record it prominently, because if the term changes, it changes the section titles and the §3→§4 spine. Do not let it block the refactor; do not let it get lost either.

### Cross-section recurrences
Three things flagged here are the *same* decisions already open in the earlier plans, and should be settled globally, not re-litigated per section: **"fabric"** (L312/L334/L342 — same as §0–1 Group 4), **framing the Stiegler IP-milieu borrowing so it doesn't read as ripping him off** (L310 — same as §1.2 L104), and **the aporia as a device** (L295/L334/L355 — same as §0/§2.1). The §3 intro draftnote (L292) also stakes the convergence on being *après-coup*, which couples to §2's après-coup decision.

### Two safe wins available now
- **L374 footnote corruption** — `[^derrida-simondon-synthesis]` has `?`-comments pasted *mid-word* ("differe`?…`nce", "recur`?…`rent causality"). These are editing artifacts, not placed comments; clean them out and confirm which (if any) of the duplicated remarks genuinely apply to the footnote.
- **L377 §4 cross-ref** — you flag "I don't think I actually take this up." Quick check of §4 settles it; if true, cut the forward-reference rather than leave a false promise.

---

## Cross-cutting decisions — settle once, then apply across §3
These ripple through multiple items below; deciding them first avoids redoing work.

- **The DR exposition & §3.2 architecture** (L359; pulls in L338/L340/L353/L355/L357). The central refactor. Build one consolidated definition-and-argument for distributed recursivity; reassign the scattered paragraphs as its parts, defenses, or draftnotes. **Decide this before any §3.2 line-editing.** Anchor it on the L336 Derrida material and the L314 Hui rebuttal.
- **Section framing — Stiegler's two questions** (L314, L316). Option (a) drop the "two-part question" device; option (b) make the two questions §3's spine. Ripples through §3.1 organization and the §3.1→ / §4 hand-offs. Recommend (b) if doing the refactor; (a) as fallback.
- **"fabric" terminology** (L312, L334, L342). Same decision as the §0–1 plan. Coin a referenceable term once; it recurs across §1–§3.
- **Framing the Stiegler IP-milieu borrowing** (L310). Same as §1.2 L104: "reached independently, he confirms it" framing rather than derivation.
- **The aporia as a device** (L295, L334, L355). Same as §0/§2.1. How much to restate it in the §3 intro and where its resolution (process-stability) is allowed to land.
- **Possible rename of "distributed recursivity"** (L374). The Derridean/Simondonian (Hegelian?) tension. ⏸ Bracket for the larger argumentative revision, but flag — it would change titles and the §3→§4 spine.

---

## Group 1 — Structural & scope decisions (keep / cut / move / reframe)
*Whole-argument judgment. Do first; a cut here can void clarity/addition items below. This is the heaviest group in §3.*

- ☐ **§3.1 (L302/L304/L310/L316)** — paragraph-level **reorganization** of §3.1 onto a visible skeleton (concretion → associated milieu/recurrent causality → typology → human/displacement → internet breaks typology). **Couples to framing decision (b).**
- ☐ **§3.1 L300** — recast "Concretization is the general tendency… not a specifically industrial phenomenon" from a defensive negation into a positive claim (concretion applies to all technical objects; what changes with the machine is the *site* of individuation), and integrate with the next paragraph.
- ☐ **§3.1 L308** — the one-sentence paragraph "It is a displacement that will return… when §3.2 asks who iterates…": stray? Keep as a seam-marker, integrate into the surrounding paragraph, or cut.
- ☐ **§3.1 L314** — Stiegler's "two-part question": keep as framing spine or drop as a device. **Couples to framing decision.**
- ☐ **§3.1 L316** — the determinate-but-unstable-marks paragraph: clarify what is happening, tie back to "concretion turning mnemonic" to *conclude* §3.1; your gut says the following paragraph (L318) can be cut.
- ☐ **§3.1 L318** — concretion-boundary / power-grid paragraph → **park in a block draftnote** (with `[^grid-gestell]` and `[^concretization-series]`), mark for the wider argumentative-arc review; check gitlog for a fuller prior version worth saving.
- ☐ **§3.2 (L359)** — build the **consolidated DR exposition**. **Couples to cross-cutting #1.** The reassignment of the paragraphs below follows from it:
  - ☐ **L349 tail** — move the post-phenomenology/mediation material into `[^verbeek-mediation]` so the body flows.
  - ☐ **L351** — late-Stiegler diagnostic paragraph + `[^late-stiegler-differentiation]` → **park in a block draftnote** (unclear what value it adds as-is).
  - ☐ **L377** — `[^hui-digital-objects]` footnote → **park in a draftnote** unless the Hui engagement can be quickly motivated; rename the referent (it is about *recursivity*, not digital objects).
- ☐ **§3.2 L342** — the nuance that *all* digital tech can iterate the mark without a who, and what is specific to the internet is doing so *as a distributed system* (which is what gives rise to the concretion-dynamic and hyper-textuality). **Possible argumentative-arc reconsideration — flag, decide its scope.**

## Group 2 — Clarity fixes (a passage is unclear/imprecise — rework)
*Local prose work — but largely **downstream of Group 1**. Hold most of these until the refactor lands.*

**§3 intro**
- ☐ **L295** — the convergence-of-two-geneses claim is unclear because concretion's logic hasn't been given yet; and consider reordering so "iterability functions without a who; the internet makes that capacity run" comes *first*, with convergence as its consequence.

**§3.1**
- ☐ **L300** — "What individuates it is functional integration" arrives out of the blue (also a "what"-opening, see Group 3) → "the technical object individuates itself through the functional integration of its parts."
- ☐ **L302** — the Guimbal-turbine paragraph circles; establish the associated milieu cleanly; make explicit that self-conditioning *is* recurrent causality, and that this is what distinguishes an individual from an ensemble.
- ☐ **L304** — "Simondon's typology" referenced before it is named.
- ☐ **L306** — ensure recurrent causality reads *as defined* at first use (L302); it currently reads as undefined here.
- ☐ **L310** — "abandoned the avoidance that makes an ensemble an ensemble" unclear; "quasi-object… meeting the criterion without becoming one" is a weak version of the argument — show *why* the internet breaks the typology.
- ☐ **L312** — "a new region appears, with a spatio-temporal manifold of its own" opaque; may need a prior gloss on the spatial boundedness of ordinary technical objects (also Group 5).
- ☐ **L314** — "scale" unclear; "he concedes the decisive point himself" arrives before the reader knows the point; "why is it an element"; "Individuation — and with it the memory operation" — why *with it*?
- ☐ **L316** — "scale-inversion" undefined (also Group 3); the opening question doesn't parse; the whole paragraph needs clarifying.

**§3.2**
- ☐ **L334** — the inert-mark/live-interval **paradox** should be made explicit rather than read as self-contradiction; check the "internet's marks" sentence against the definition just given (repetition).
- ☐ **L336** — "the second concretion" unexplained (also Group 4/5); the post-em-dash "identity… in difference that iterability names" doesn't parse; "Iteration remains impure" reads unmotivated.
- ☐ **L338** — "in its concrete working" — what does *concrete working* mean here?
- ☐ **L349** — "Transductivity binds… but not every event within the relation" — clear enough?
- ☐ **L374** — the footnote's claims are hard to follow (and see the corruption note in Group 6); the Hegelian-tension reflection is conceptual, not prose — see cross-cutting #6.
- ☐ **L377** — the Hui reference is too vague; motivate the engagement or park it.

## Group 3 — Local style & phrasing
- ☐ **§3.1 L300** — "What individuates it is…" — the "what"-opening tic (watch-item carried from the §0–1 plan).
- ☐ **§3.1 L302 / L312** — "no accident" phrasing → state the point positively.
- ☐ **§3.1 L310** — "caches form" (form?); "Spatial boundedness has ceased to mark the difference" reads as an add-on — cut unless it earns a place.
- ☐ **§3.1 L316** — "scale-inversion" → just "inversion"; consider removing the "too determinate to be mere energy" remark.
- ☐ **§3.2 L334** — "A printed sign lies idle… the mark rests unchanged" repeats the preceding sentence.
- ☐ **§3.2 L336** — "the recurrent causality just discussed traced --" → colon?; "That the result is iteration…" sentence-opening reads unsmooth — restructure.
- ☐ **§3.2 L374** — "In other words" flow; the "The Simondonian individual…" opening (same "smoothness" complaint as L336).

## Group 4 — Terminology
- ☐ **"fabric"** (L312, L334, L342) — coin the term. **Cross-cutting #3.**
- ☐ **"distributed recursivity"** rename question (L374). **Cross-cutting #6, bracketed.**
- ☐ **"second concretion"** (L336) — is this a keeper term or a passing phrase? If keeper, define it; if not, drop.
- ☐ **"mark" vs "inscription"** (L334) — decide which term carries the §3.2 argument.
- ☐ **mnemotechnics vs mnemotechnology** (draftnote L330) — verify Stiegler's distinction; if it holds, the internet is a *mnemotechnology* (introduce at the grid passage or §3.2 opening).
- ☐ **term for non-symbolic memory** (draftnote L364) — "operative memory" / "practical retention," or does "determinate content" suffice as the criterion?
- ☐ **Hui footnote referent** (L377) — rename from "digital-objects" to "recursivity."

## Group 5 — Content to add / develop
- ☐ **The DR exposition itself** — the major addition. **Cross-cutting #1 / Group 1.**
- ☐ **§3.2 L334** — make the inert-mark/live-interval paradox explicit (turn the apparent contradiction into a stated structure).
- ☐ **§3.2 L336** — explain "the second concretion."
- ☐ **§3.2 L342** — develop the internet-as-*distributed*-system distinction (vs. all digital tech) — possibly an arc-level addition.
- ☐ **§3.1 L312** — a short gloss on the spatial boundedness of ordinary technical objects, to make "a new region / spatio-temporal manifold" land.
- ☐ **§3.1 L316** — a closing tie-back to "concretion turning mnemonic" to conclude the subsection.

## Group 6 — Verification & checking (mechanical, delegable)
- ☐ **§3.1 L300 / L304** — the `[@tt1, p. 68]` Stiegler citations on Simondon material: verify and decide whether they are needed (L300 flags one as "a bit strange").
- ☐ **§3.2 L340** — `TODO`: one verified technical citation for the BGP/CDN examples (Tanenbaum covers both).
- ☐ **§3.2 L374** — `[^derrida-simondon-synthesis]` is **corrupted**: `?`-comments are pasted mid-word ("differe…nce", "recur…rent"). Clean out the artifacts; confirm which remarks genuinely apply.
- ☐ **§3.2 L374** — verify the Derrida *Speech and Phenomena* claim `[@derridaspeech, pp. 61, 66]` ("I feel slightly out of the water on this one").
- ☐ **§3.2 L377** — verify §4 actually takes up the Hui tertiary-protention/iterability temporal difference; if not, cut the forward-reference.
- ☐ **draftnote L330** — verify the mnemotechnics/mnemotechnology distinction in Stiegler.

## Group 7 — Affirmations (no action unless paired)
- §3.1 L314 — "this rebuttal was really good" (the Hui rebuttal) — *anchor for the refactor; couples to the framing decision.*
- §3.1 L312 — "I like this idea" (concretion by a route Simondon did not describe) — *paired* with the fabric rework.
- §3.1 L312 — "Nice framing" (the new-region finding) — *paired* with an opacity flag.
- §3.2 L336 — "really smooth and good argumentation here"; "this concluding sentence was really good!" (the Derrida-iterability core) — *anchor for the DR exposition.*
- §3.2 L340 — "a good summary… and a nice image" (dead vs. live interval) — *paired* with the DR-comes-too-late structural critique.

---

## Suggested order of passes
1. **Cross-cutting decisions** — above all, the DR-exposition decision and the framing thread; then fabric, the Stiegler borrowing, the aporia. The DR/rename reflection (L374) is bracketed but recorded.
2. **Park the scaffolding (Group 1 draftnote moves)** — L318, L351, L377, and the L349 tail. Batch this first so the section's real spine is visible.
3. **§3.1 reorganization** — onto the skeleton, before any §3.1 line-editing.
4. **Write the §3.2 DR exposition** — built on the L336 Derrida core and the L314 Hui rebuttal; then slot the surviving paragraphs (process-stability L355, archive objection L353, transductivity objection L349, grid contrast L357) around it as defenses/consequences.
5. **Groups 2 + 5 paragraph-by-paragraph** — only *after* the refactor; most clarity flags will have moved or dissolved.
6. **Group 3 leftovers**, then the **Group 6 verification sweep** last. Quick wins now: the L374 footnote corruption and the L377 §4 cross-ref.
