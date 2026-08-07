# Step 9 Rundown -- verification (2026-08-07)

**Scope:** plan §8 step 9 (ledger 9.1--9.4). This closes the revision plan.
**Mode:** autonomous, adversary sole gate; citation verification delegated to subagents using the find-source and read-source skills, at the author's instruction.
**Checkpoint:** `d0ff5db` -> step 8 closed at `70da328`; step 9 committed in stages.
**Wordcount:** 12,577 -> **12,547** (**-30**). The step both repaired and shed: citation locators added ~10, and removing the misread Cerf quotation returned -25.
**Final metrics** (prose-only view): antithesis 5.7/1k (improved from 5.9), §-refs 5.5/1k, banned words 1 (the author's `thereby` at §1.1 ¶4), no conclusion-flavoured endings.

---

## Headline: the draft did not compile, and six of eight citations were defective

Two things step 9 existed to catch, both of which it caught, and neither of which any earlier step could have.

**The build was broken and had been since 3 August.** `generate_draft.py` aborted on a footnote reference with no definition. The cause was not a broken reference but a **marker-adjacency defect**: where two inline `?`-markers are written back-to-back with no space, one note's closing backtick abuts the next one's opening backtick and forms ` `` `, which Markdown reads as a two-backtick code delimiter. That defeats marker-stripping for the whole paragraph, so audit-trail text inside markers leaks into the linted document. `[^end-to-end]` appears only inside a marker recording its own deletion; `[^productive-epoche]` was reported unreferenced for the same reason. Ten adjacencies existed (five from July, one from step 3, four from step 8). Fixed; build clean.

**This defect recurred once during step 9 itself**, when a newly added marker abutted an existing one. Both the step-8 backtick-in-marker leak and this are the same family. **Standing rule, now recorded twice: never put a backtick inside a `?`-marker, and always leave a space between adjacent markers. Run the build, not just the word counter, at any gate that adds markers.**

**Citation verification: 8 loci, 2 clean, 6 defective.** Every source was read from the actual PDF with the edition confirmed -- which mattered: the Tanenbaum is the 6th *Global* Edition, which repaginates against the US 6th.

| Locus | Verdict |
|---|---|
| Tanenbaum pp. 151--152, postal analogy | VERIFIED (packet switching generally, as the draft claims) |
| Tanenbaum p. 449, IP/interface quotation | WRONG PAGE -> **pp. 448--449** |
| Tanenbaum pp. 378--380, master-map | **SELF-REFUTING** -> pp. 460, 480 |
| Abbate pp. 137--138, TCP/IP transition | WRONG PAGE -> **pp. 140--141** |
| Abbate p. 130, Cerf quotation | page/wording/attribution VERIFIED; **quotation misread** -> removed |
| John p. 281, transcontinental telephony | **WRONG PAGE + number unsupported** -> p. 346 |
| Saltzer 1984 | VERIFIED (author supplied the PDF mid-session); no locator derivable |
| Cerf & Kahn 1974 | claim VERIFIED; **locator was a trap**; section locators supplied |

### The three that needed argumentative repair, not a page swap

**1. Tanenbaum's master-map limb cited pages that state the opposite.** §1.2 claimed "no node holds a master-map" citing pp. 378--380 -- §5.2.5 **Link State Routing**, which opens *"the complete topology is distributed to every router."* Quoted beside the claim, that range reads as self-refuting to anyone who opens it.

The claim is true and properly sourceable: p. 480, *"no router could be expected to know the entire topology. OSPF had to be designed so that no router would have to."* The pin now splits across the two limbs it can support (p. 460 for any-node-to-any-node, p. 480 for the master-map), with the **trust limb moved outside the pin behind a semicolon** -- Tanenbaum supports no trust claim anywhere, and his BGP treatment frames interdomain routing by policy. The trust frame stays as the author's own characterization, warranted by the paragraph's own next two sentences ("nothing stopping an intermediary node..."; "only so far as they cooperate"). Re-grounding it on policy was ruled against: it would pull economics and governance into a section already ruled against expansion.

**The most interesting finding of the whole step, and it favours the paper.** A link-state router holding a full topology *is* a local coordinator with a local map -- which is exactly the structure plan §3.10 requires. §3.2 B2's `there are iterators, but no iterator of the whole` absorbs link-state routing without amendment. The verification sharpened the philosophical claim's precision rather than threatening it, and no damage runs into §3.2 or §4.

**2. John's distance figure traces to publicist rhetoric about a different event.** p. 281 is Western Electric switchboard mechanisms -- signal lamp, howler, busy signal. The 1915 date and the New York--San Francisco route are verified at p. 346. But "roughly 5500 km" is contradicted by John's own chronology (2,900 miles, p. 422), and the matching figure ("3,400 miles") occurs once in the book, inside a quotation from Bell lawyer A. Lincoln Lavine about the **July 1914 test call**, which John frames as publicist rhetoric. Distance dropped unconditionally; pin moved to 346.

`a single circuit` was **retained** on the adversary's own correction: repeaters amplify a circuit rather than dividing it, so the vacuum-tube amplifier does not falsify it. It is unsourced-but-true, an uncontested property of circuit switching already asserted by the sentence's opening clause. Fallback on record if the author wants zero residue: cut the clause, at the cost of the sentence's one vivid detail.

**3. The Cerf quotation was misread, and the quotation is now out.** Abbate p. 130 reads *"Cerf (1980, p. 10) wrote: 'The Internet Protocol (IP) has been designed around the premise that...'"* -- so page, wording and the `quoted in` attribution are all correct. **Nothing was miscited; a quotation was misread.** That is a materially lower-severity finding than it first sounds.

Cerf's subject is **IP**, not the stack, and his premise is agnosticism about the **constituent networks** IP runs over. The sentence's claim is agnosticism about the **payload**. Three agnosticisms were in play once Saltzer was checked -- his is about *function placement* on an epistemic premise -- and the draft's is the one nobody stated.

The repair went through two rounds. The adversary first approved separating the two agnosticisms in place, then **reversed itself**: any construction keeping the quote inside that sentence lets its authority bleed onto the uncited claim beside it, and the intermediate wording proposed (`as indifferent to the networks it crosses as to the bits it carries`) asserted the payload half *by parallelism* -- the defect being repaired, re-introduced as syntax. Removal was ruled the only clean branch, at **-25 words**, the largest honest saving of the step.

It also dissolved a constraint rather than creating one. `reliable` had to go only if the subject became the internet protocol; with the quotation gone the subject stays the whole stack, TCP supplies reliability, and the word is simply correct.

**Sourcing note the author should weigh.** Payload-agnosticism is now cited by nobody. The adversary explicitly **withdrew** its earlier judgement that the claim was "independently warranted" within §1.2 -- the paper *asserts* it at `[^packet-roles]` and the third-question landing, and assertion is not warrant. The claim is true, textbook, and a load-bearing empirical premise for §3.2 B4's third feature. Options: source it from Tanenbaum with a **verified** page, or leave it in the paper's own voice, which is honest and defensible. What was not defensible was the previous state -- a quotation standing next to it that a reader takes as sourcing it. **Do not invent a page.**

**Available as drafting, not verification:** Cerf's premise correctly read is the design principle that makes the internet a network of networks -- which §1.2 ¶3 already asserts and §3.1's ensemble argument runs on. That is the quotation's true home, at ≈ +25, netting ~0 against the removal. Relocating a quotation into a new paragraph is drafting, so it was routed to the author rather than taken at step 9.

### Saltzer vindicated a step-6 decision

The author supplied the PDF mid-session. Step 6 weakened "the network *never* operates on content" to "is *designed* not to operate on what it carries". That turns out to have been **required, not merely cautious**: the paper licenses in-network implementation explicitly (*"Sometimes an incomplete version of the function provided by the communication system may be useful as a performance enhancement"*), names hop-by-hop retry *"inside the network"*, and licenses automatic encryption by the subsystem. The original wording would have been flatly false. The paper calls itself *"not an absolute rule, but rather a guideline"*, which backs the modal framing.

No locator: the available PDF is the MIT authorial reprint paginated 1--10, not the journal version, so no page in 277--288 is derivable without guessing.

### Cerf & Kahn: the obvious locator was a trap

`HOST-to-HOST` occurs exactly once in the paper -- inside the design alternative the authors **reject** (*"For this reason, we select the method of Case 2)"*). Sitting immediately after the italicized term, the bare citation read as sourcing the phrase. Pin moved off the term and onto the claim, with section locators ("The Gateway Notion", "Segment and Packet Formats") since the IEEE reprint carries no journal pagination. The term itself stays -- standard in the literature independently of this paper.

## Success criteria (ledger 9.3): 14 met, 1 qualified, 1 partly met

**Criterion 7 -- and the adversary upgraded its own verdict here, which matters.** The criterion asks that a pre-digital archive not be an instance of second-degree iterability, and that the paper say why *in one sentence*.

Its pre-read described the answer as "assembled across three sections". On review it withdrew that: the paper has **two** one-sentence answers, each carrying one leg against a *named* pre-digital case.

- §2.1, the automaticity leg: `manuscripts recopied, editions revised -- but through the detour of _whos_; on the network, part of that working-upon passes into the system itself, automatic and internal.`
- §3.2 B3, the recursion leg: `Every prior mnemotechnics divided a fixed apparatus from the content inscribed in it: the press did not become what it printed. On the internet that dividing line is itself an effect of the process -- the apparatus sediments, and what it holds becomes apparatus in turn.`

B3's is the sharper of the two and is precisely the library-catalogue killer: **a lending library's catalogue does not become the books.** It had been missed in the pre-read.

**Both merge sites are blocked, and blocked by the paper's own standing rules rather than by taste.** §2.1 cannot take the recursion leg because distributed recursivity has not been introduced -- ledger 6.1 already rejected a §1.1 wording on exactly this ground, that it would pre-announce a finding delivered only after the concretion argument. B3 cannot take the automaticity leg without re-opening the paragraph ledger 3.7 protects as "cannot be footnoted or cut, only tightened."

**And there is a tension inside the plan itself.** Plan §3.11, added in the same change-log entry as this criterion, says the draft "owns the differentiator at **two sites**." Plan §9 asks for it "in one sentence." The plan never reconciled the two. So the shortfall is a **plan-internal inconsistency, not a draft failure**: the draft satisfies the guard §3.11 actually specifies and misses only the stricter phrasing §9 used for the same requirement.

**Recorded as: met in substance at two sites; unmet on the letter of "one sentence"; not fixed.** A bolt-on naming "a lending library" would be exactly the examiner-anticipating insertion this draft has avoided throughout. If it comes up in a defence, quote B3 first.

Criterion 15 is met with a qualification worth knowing: §0 asks two questions and §5 restates and answers only the transcendental one. The empirical one is answered in §3 and recalled at §5 b4. Defensible by design, but it is one of two.

## Other findings acted on

- **`[^positioning]` was unterminated** -- open parenthesis, no closing bracket, no full stop, in §0's apparatus.
- **§4 ¶5 wrote `hypertextual` unhyphenated**, which on the paper's own stipulation two lines later (`[^www-hypertext]`) names the document format -- the exact reading that footnote exists to block.
- **§5 b1 defined the paper's core term by addressability alone** (`a networked mark held under an address`), the one feature plan §3.6 demotes and §3.2 B4 spends a clause negating, dropping §0 ¶6's rendering operator. As the paper's last characterization of its own core term it undid the definition §0 landed. Repaired to `a difference rendered determinate and operable as a mark by the organization that holds it` -- the adversary corrected my first wording, which inverted the definition's direction (mark-status is the *result* of the rendering, not its input) and would have collapsed plan §3.1's levels 1 and 2 in the appositive.
- §4's close shed its signposting sentence; §5 b6's six-colon paragraph took two breaks (the "moment of arrival" colon kept); `[^www-hypertext]`'s duplicated proposition merged.
- **§3.2 B4's antithesis density is largely irreducible and is recorded as accepted-at-density.** Five of its six constructions are plan-mandated -- a do-not-claim guard, plan §5.2 phrase-bank, the anti-homogeneity guard, the foil antecedent, and plan §3.10's ruling in the draft's own words. Only one was genuine redundancy and it was dropped. Mutilating five guards to move a metric was ruled the wrong trade.
- **The em-dash flag, standing since step 6, was a measurement artifact.** `style_arbiter.py` counts `--|—`, sweeping in citation page ranges and word-joins; 16 of 234 are not prose dashes. True density 17.4/1k, under the arbiter's own 18.0 threshold. Closed without touching §4 ¶5 or ¶6, the two paragraphs where dash density is genuinely worst and which are also the most heavily protected in the section.

## Author calls still open

1. **§1.1's heading** -- `Cyber-Experience` (capital E) against `cyber-experience` in the body, and it is now the only subsection heading joined by a dash rather than a colon.
2. **§1.1 ¶4's `thereby`** -- the last banned-word token, in author-written wording.
3. **Ledger 9.4** -- the parked *espacement* clause, whose earmarked home (§4 ¶6's protention passage) exists.
4. **Criterion 7** -- accept as partly met, or take the declined one-sentence fix.
5. **The word target.** 12,585 against route 3's 12,200--12,300. Everything honestly available totals roughly **−70**: §4's close (taken, −6), `[^www-hypertext]` (taken, −6), the John clause (~−10 if the author wants zero residue), and the author's own marked `[^differance-materiality]` tail (~−45). That does not reach route 3, and nothing further is available without cutting plan-mandated content. **The recommendation, driver and adversary concurring, is the one the ledger has circled for seven steps: re-cost the target rather than the paper.** The question that decides it -- whether ~12,015 was ever derived from a real submission ceiling or is an estimate that hardened into a number -- cannot be answered from inside the draft.
