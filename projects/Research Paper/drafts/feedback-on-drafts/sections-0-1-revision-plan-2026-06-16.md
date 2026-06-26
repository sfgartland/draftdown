# Revision Plan — §0 and §1

**Date:** 2026-06-16
**Source:** inline `` `?` `` comments in `working-draft-repaper.md` (the comments are the source of truth; this plan only triages them)
**Scope:** §0 Introduction, §1.1 Cyber-Experience, §1.2 Cyber-architectonics. Issues in §2–§5 are out of scope here.
**Note on line numbers:** current as of this draft; within-line edits don't shift them, but later additions will. Each item carries a short anchor phrase as backup.

## Legend
- ☐ open — not yet addressed
- ⏸ bracketed — deferred by your explicit decision
- ⌛ deferred — an in-draft `? DEFERRED` note has been placed
- 💡 recommendation given — advisory text ready, awaiting your go
- ✅ handled this session (listed for record only)

---

## Already handled this session (batch 3 — local style/phrasing)
- ✅ L26 — `seemingly unstable` → `seemingly _unstable_`
- ✅ L107 — abrupt protocol-analogy opening → `? DEFERRED` note placed (see group 3)
- ✅ L119 — de-clefted: *"A decentralized, trust-based routing system moves the packets…"*
- ✅ L121 — de-clefted + bound to packets: *"Their agnostic design has made the internet so successful."*
- ✅ L123 — indifference point frontloaded; host-to-host now follows as its ground
- ✅ L409 — *"The format does, however, neatly illustrate…"* (this one is §4, handled opportunistically)

---

## Cross-cutting decisions — settle once, then apply across §0–§1
These ripple through multiple items below; deciding them first avoids redoing work.

- **Voice: "I" vs "this paper"** (raised at L24). One decision, applies throughout.
- **"fabric" terminology** (L123 ×2). Coin a referenceable technical term or accept "fabric"; affects every later use.
- **The aporia as a device** (L26 "reads as constructed"; couples to the bracketed §2.1 L219 forward-ref). How much to "construct" it in §0 and how early to resolve it.
- **"what"-opening tic** — pattern, mostly cleared at L119/L121; watch for stray recurrences in later passes.

---

## Group 1 — Structural & scope decisions (keep / cut / move / reframe)
*Whole-argument judgment. Do first; a cut here can void clarity/addition items below.*

- ☐ ⏸ **§0 L18** — is the "separate worlds" thesis still load-bearing, or drop it? (×2: the framing sentence *"these two realities… irreducibly separate"* + the map-app example) — **bracketed**
- ☐ **§0 L18** — world-conditioning claim is grander than the memory claim → derive it *from* memory (*"The internet doesn't sit alongside the world; it inflects how the world is given."*)
- ☐ **§0 L26** — the aporia "reads as constructed" → restructure so the suggested solution isn't pre-loaded into the *Either/Or* formulation
- ☐ **§0 L28** — does the "two faces / distributed recursivity + hyper-textuality" claim still hold under current framing, or is it superseded? (*"Together with distributed recursivity, these are two faces…"*)
- ☐ **§0 L34** — cut the Hui / late-Stiegler tail from `[^positioning]`?
- ☐ **§1.1 L72** — *"beep signals that my run has truly begun"* implies internet-centrality → keep or move?
- ☐ **§1.1 L78** — import the modality-not-givenness nuance from §4 into §1.1? (risk: too condensed/obscure)
- ☐ **§1.1 L80** — *"possibilities of experience the internet has enabled… leaves no one without a stance"* too strong → keep+modify (check old formulation) or cut the baggage
- ☐ **§1.2 L102** — paragraph is inverted: introduce *"such networks"* **after** TCP/IP is named, then the three features
- ☐ **§1.2 L117** — *"Address ranges are distributed hierarchically"* — is this a repetition of the prior "addresses are hierarchical"?
- ☐ **§1.2 L121** — is *"most commonly TCP packets"* specification necessary?
- ☐ **§1.2 L121** — add a note on the packet's own *form*? **Watch the hylomorphism risk** (incompatible with the Stiegler–Simondon framework — you flagged this as needs-looking-at)
- ☐ **§1.2 L123** — duplication: three-features + inter-net etymology made twice in the subsection → trim the earlier paragraph, or deeper revision?
- ☐ **§1.2 L125** — Tanenbaum treated as too authoritative (it's a textbook = consensus summary, not a theoretical source) → remove/rephrase the last point of `[^end-to-end]`?

## Group 2 — Clarity fixes (a passage is unclear/imprecise — rework)
*Focused prose work, but local. Best done paragraph-by-paragraph alongside Group 5.*

- ☐ **§0 L24** — distributed-recursivity gloss unclear (*"recursive in that the system's output continuously becomes its own input"*) → check your old definition
- ☐ **§0 L24** — *"makes the internet a system of inscription that continuously rewrites itself"* → make the point clearer
- ☐ **§0 L26** — is the effacement/difference point clear enough? (+ candidate paragraph break before *"Stiegler emphasizes…"*)
- ☐ **§0 L28** — unclear referent ("these")
- ☐ **§0 L30** — *"structurally rather than diagnostically"* feels imprecise → rephrase
- ☐ **§1.1 L74** — *"This data feeds back immediately"* — feeds back **where**? unclear
- ☐ **§1.1 L74** — paragraph cut too heavily; sentences no longer connect
- ☐ **§1.1 L76** — unclear referent of "this" (points two paragraphs back) → easy fix?
- ☐ **§1.1 L76** — *"data generated… across the network"* point unclear
- ☐ **§1.1 L76** — predictive-metrics sentence unclear → hedge the unclearness or resolve it
- ☐ **§1.2 L100** — closing telephone/packet comparison feels unmotivated → stronger open/close of the opening
- ☐ **§1.2 L102** — referent of *"such networks"* unclear (tied to the L102 inversion in Group 1)
- ☐ **§1.2 L107** — *"a mechanistic physics of cyberspace and its matter"* opaque → clarify both what you mean and why it interests you
- ☐ **§1.2 L109** — does the logic of `[^not-lessig-layers]` hold?
- ☐ **§1.2 L117** — does the hierarchical-addressing claim-chain hold logically? (*"Because the protocol must route data globally… addresses are hierarchical"*)
- ☐ **§1.2 L117** — *"it really refers to a network interface"* — why does this matter?
- ☐ **§1.2 L117** — *"data moving through this space is not bound to these borders"* feels like an add-on
- ☐ **§1.2 L123** — *"Cyberspace is therefore not only a space through which data moves."* abrupt + wholly negative (compounded by the next sentence also opening negatively)
- ☐ **§1.2 L123** — the host-to-host / endpoints-constitutive point is obscure → what exactly are you saying?
- ☐ **§1.2 L123** — link between the indifference point and the three examples (*retain / recompose / return as readiness score*) unclear
- ☐ **§1.2 L123** — determinate-memory point was clearer pre-revision; also *"encounter itself in… determinate form"* may mislead re Hegel/Derrida (not a self-externalization-and-return as in sublation)

## Group 3 — Local style & phrasing (remaining)
- 💡 **§0 L20a** — drop the italics on *is* (*"It _is_ a feature…"*). **Recommend: drop** — the contrast is already carried by "not unique to the internet → as such."
- 💡 **§0 L20b** — *"and of technique conceived as skillful activity in a broader sense"*: cut the clause (the hammer/car examples are object-side; the skill axis already lives in `[^positioning]`). **Then switch "technology as such" → "technics as such"** (more precise; plants §2 vocabulary). Watch: *"technologically inflected"* two sentences on — leave as is, or "inflected by technics at every turn"; **don't** use "technically inflected."
- 💡 **§0 L20c** — abrupt jump to *"My wager is this:"* **Recommended bridge:**
  > …But the café guest's statement implies something distinctive about the internet — and to name that distinctiveness is the wager of this paper: the material network of cables, routers, and base stations that constitutes it organizes experience…
  (keeps "wager" as a named noun for the later *"This wager is not that…"*; drops "is this:"). Tighter alt: *"What that is, I will put as a wager: …"*
- ⌛ **§1.2 L107** — abrupt protocol-analogy opening. **DEFERRED note placed.** Plan: move the protocol = standard gloss (the diplomatic/legal analogy) up to **open §1.2**, before TCP/IP is first named. This also discharges the §1.2-opening draftnote (stress the account's abstractness + define protocol = standard from the start, deferring the concrete example to Simondon).

## Group 4 — Terminology
- ☐ **§1.2 L123** — *"fabric"* too indeterminate, and reused later in the same sense → coin a referenceable, more informative technical term (appears ×2: *"The fabric never operates…"* and *"indifferent fabric"* in the DR conclusion). See cross-cutting decisions.
- ☐ *(sibling, draftnote at L112)* — whether to make *"inflection"* a central term (it avoids the static-triad implication of "mediation") and footnote the choice.

## Group 5 — Content to add / develop
- ☐ **§0 L22** — expand *"grasped through its own concrete operation"* with a subordinate clause arguing we therefore need a *singular* account of the internet
- ☐ **§0 L32** — motivate the §2 gloss by *why* we need to do this (epiphylogenesis/tertiary retention + empirico-transcendental structure)
- ☐ **§0 L32** — rewrite the §5 entry in the section-map — it's a bit empty
- ☐ **§0 L34** — you're preempting your co-constitution argument (the epiphylogenetic thesis) → flag it as an assumption at this point
- ☐ **§1.1 L72** — add the dual-meaning-of-*sens* (sense/direction) reflection (currently a footnote placeholder), as the explicit definition of orientation
- ☐ **§1.1 L80** — is the *"precede such differentiation"* claim fully nuanced? Possibly a more elegant synthesis version hiding in the paper
- ☐ **§1.1 L80** — point to the TCP/IP stack as the conventional backbone/essence of the internet?
- ☐ **§1.2 L104** — frame `[^stiegler-IP-milieu]` so it doesn't read as simply ripping off Stiegler (you reached the milieu point independently; he confirms it)
- ☐ **§1.2 L109** — justify why we need an account of *the space* for the broader memory/inflection project (`[^not-lessig-layers]`)
- ☐ **§1.2 L119** — *"rendering cyberspace traversable at the speed of light"* → swap term (just "space", or "making space traversable… as cyberspace"); the sentence also feels tacked on
- ☐ **§1.2 L121** — weave the Cerf design-principle citation more smoothly into the argument for better flow
- ☐ **§1.2 L123** — clarify what it means that distributed recursivity is operating "at the architectural level" (and that it is *not* yet the full thing)

## Group 6 — Verification & checking (mechanical, delegable)
- ☐ **§0 L24** — is the *"§1 develops distributed recursivity"* cross-ref correct? *(also carries the voice question — see cross-cutting)*
- ☐ **§0 L34** — verify the §3.2 cross-reference holds (*"its restriction to the appearance of mediation… §3.2"*)
- ☐ **§0 L34** — verify the **Wolff** citation `[@wolffTechnologyCriticalSocial2016, pp. 345–349]` (important — he will read it)
- ☐ **§1.2 L107** — check the git log whether `[^OSI-model-imagination]` was moved here or further down (and whether an edit was lost)
- ☐ **§1.2 (class)** — the ~10 `^[Verify citation against source manually]` footnote flags throughout §1.2 (John, Tanenbaum, Abbate, Cerf, Saltzer) — a single verification sweep

## Group 7 — Affirmations (no action unless paired)
- §0 L20 — *"this lands pretty good now"* (the wager paragraph)
- §1.2 L119 — *"really good sentence summarizing what is going on"*
- §1.2 L123 — *"I like this pulling of DR at the architectural level"* — paired with a clarify ask (also in Groups 2/5)

---

## Suggested order of passes
1. **Cross-cutting decisions** (voice; "fabric"; aporia-as-device) — they ripple, so lock them first.
2. **Group 1 (structural/scope)** — cuts here void downstream clarity/addition items, so resolve keep/cut/move before polishing.
3. **Groups 2 + 5 together, paragraph by paragraph** — clarity rewrites and the additions usually touch the same sentences (esp. the L123 cluster and the §1.1 running-example paragraphs).
4. **Group 3 leftovers** (the L20 set) + the **deferred L107 reorder**.
5. **Group 6 verification sweep** last — mechanical, and best done once the prose is settled.
