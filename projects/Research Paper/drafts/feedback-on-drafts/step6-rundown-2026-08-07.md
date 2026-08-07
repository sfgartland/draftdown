# Step 6 Rundown -- §1.2 corrected, §1.1 aligned (2026-08-07)

**Scope:** plan §8 step 6 only (ledger 6.1--6.6). Autonomous, adversary-gated per passage, per the author's session-start ruling.
**Checkpoint:** `8a80bca` -- the draft was clean at session start, so HEAD was the checkpoint; no pre-edit commit was needed.
**Wordcount:** 12,555 -> **12,609** (+54). §1.2 1,261 -> 1,313; §1.1 633 -> 635.
**Companion records:** `implementation-ledger-2026-08-06.md` (6.1--6.6 closed), `parked-prose.md` (all cut prose verbatim, with two named reserves), `? DRAFT-2026-08-07 Claude:` markers at every edit site.

---

## THE THING TO READ FIRST: a styleguide neither driver nor adversary had read

Mid-session the author intervened: "This is not my idiom, it is a result of AI writing, there is a styleguide you can check out."

I had calibrated register by reading the archived Hegel essay and the draft's own prose, and had proposed a sentence in the `X is a Y, not a Z` shape. That method is wrong, and the correction generalises beyond this step: **the working drafts contain AI residue that the styleguide exists to correct, so the draft cannot be used as evidence of the author's voice.**

The authoritative source is `feedback-on-drafts/_archive/styleguide-prompt.md`, with metrics from `drafts/style_arbiter.py`. Rules that bind every later step: the antithesis (`not X but Y`, `X, not Y`, `rather than`) is rationed at roughly one per 150 words and its over-use is named "the new enemy"; an opposition is better staged through movement -- grant the expected position, then turn it -- than asserted in a clause; enact rather than signpost; `thereby` is banned outright.

Consequence for this step: **the adversary never received the correction.** It logged zero tool rounds before its session budget ran out, so my styleguide message was still queued when it produced its verdict. Two of its proposed landings use the banned construction verbatim (`An endpoint is a role, not a place`; `Decentralization is a fact about the routing, not about the network's governance`). I took its substance and restated both, marking each site. **Those two wordings are the only things in this step that carry adversary approval on substance but not on wording.** The adversary is unavailable until 2am Brussels; if you want them re-vetted before step 7, that is the one outstanding gate.

Standing style facts, prose only (markers stripped -- the raw arbiter run counts review apparatus as prose and is misleading): antithesis 5.9 -> 6.0/1k, under the ~6.7 ceiling; em-dashes 19.5 -> 19.4/1k, **over target and a standing flag for step 8/9**; §-refs 5.6/1k, within target; `thereby` 6 in prose, for the step-8/9 sweep.

---

## What was done

**The headline finding: universal reachability was stated four times in §1.2, not once.** The ledger booked `every mark lies open to rewriting from any address`. The adversary found the identical claim standing three more times, twice within the same sentence-pair: `together they settle where anything can happen to a mark`, `made completely accessible`, and the appositive `anything, at any host`. Repairing only the booked token would have left the claim intact.

- **6.1 §1.1 close.** `continuously and automatically worked upon by a distributed system` -> `held by a distributed system able to work upon them automatically`. The working-upon now attaches to the system rather than attributively to the potentials; `automatically` survives as §3.11's constitutive differentiator; `potentials` survives because decision 3 is open. My `can work upon them` was rejected for doubling the sentence's own modal; `able to` is the author's own form at the §3 intro.
- **6.1b** the keyed twin at the stack ¶ moved in step: `continuous working-upon` -> `automatic working-upon`.
- **6.2** all four reachability tokens repaired; end-to-end converted from an exceptionless fact to the design principle it is (`is designed not to operate on what it carries`), and `every operation falls to the endpoints` narrowed to `operations on content`. The per-operation constraint is discharged by a worked case rather than a rule: "A cache in the middle of the network stores what passes through it, and for that operation it is an endpoint."
- **6.3** new sentence after the Tanenbaum citation: "Decentralization is a fact about the routing alone: the addresses are allocated hierarchically, and each network is administered by its own operator."
- **6.4** IP ¶ verified unchanged. Topology option declined by you; the adversary independently leaned the same way.
- **6.5** six back-references verified, none needed editing. The sixth was not in the booked list: §1.2's limit ¶ recalls §1.1's question as `marks so held`, which the 6.1 repair makes *more* exactly true, since `held` now appears in the question itself.

**Why the end-to-end repair was not optional.** `The fabric never operates on what it carries` was false on the section's own terms: ¶5 grants that an intermediary may read a packet's raw content, §3.1's milieu argument runs on caches forming where requests concentrate, and `[^packet-roles]` denies exactly that layer ontology two paragraphs above. The body was contradicting its own footnote, and §3.2 B3 cites that footnote as "(§1.2)". Verified against the source: Saltzer, Reed and Clark's 1984 paper itself allows partial in-network implementation "as a performance enhancement", so the design reading is the faithful one.

---

## Rulings to record against later steps

1. **`every mark lies open to` is LICENSED** -- the universal quantifies the standing capacity plan §3.2 requires, and is what makes the unchanged PDF belong to the field (§4 ¶5). Same status as 5.4's `held returnable`. Step 8 must not re-open it.
2. **`[^packet-roles]` is PROTECTED** -- it is §3.2 B3's citation ground; not to be edited, trimmed, or merged into the body.
3. **Decision 5 settled by use, no insertion.** Routing's enabling role and its exclusion from the compositional payoff are both already on the page at four sites: ¶4's `fetched, by address, into composition`, §3.1's `sine-qua-non condition through which every node functions`, ¶6's `the composing falls elsewhere`, and the limit ¶'s `a system of distribution and nothing more`. §9's criterion is met; step 9 should verify the settlement rather than re-derive it.
4. **Step-8 seam:** with administrators now named in §1.2, check that §3.2 B2's `No who works the interval` reads as written -- administrators govern the organization, they do not perform the interval's operations. Plan §3.10 makes these compatible; this is verification, not conflict.

## Booked for step 7

- **§0 ¶6 now states the banned claim alone.** It carries the exact twin of the clause 6.1 just repaired -- "electromagnetic potentials, continuously and automatically worked upon by the system that holds them" -- and its own marker names it the §0 half of the §0/§1.1 question pair. It was **not** previously booked; added at ledger 7.2a.
- **`[^OSI-model-imagination]` is now false, not merely stale.** It still ends "§4 develops this as the network's _enacted syntax_", but decision 13 retired the term and §4's body is enacted-free. Left in place because 7.9 books it and it carries a decision-16 saving step 7 is meant to bank. Highest-priority orphan.

## Author-calls to review

1. **The two restated wordings** (6.3's sentence, and the cache case at the host-to-host site) -- adversary-approved on substance, restated by me for the styleguide, not re-vetted.
2. **Named reserve, denied as an in-step cut:** §1.2's smartphone example (~25 words). The adversary refused to cut it -- unbooked prose, under a HANDLED user ruling, and the section's only concrete anchor, rhyming with §1.1's "notification on a friend's phone" and §5's "surfaces later on a friend's screen". Routed to you.
3. **Named reserve, not taken:** `carried by a transport designed to touch none of it` (−9), now a near-duplicate of the repaired end-to-end sentence four sentences above.
4. **Route 3 gains its fourth data point.** Step 6 splits roughly +8 correction / +46 plan-required addition. The adversary corrected its own pre-read here: it had written that nothing in §1.2 was plan-mandated content, and withdrew that for two items. It ruled explicitly against scavenging §1.2 to reach neutrality -- the section is now the paper's most heavily corrected passage and the remaining fat is prose you have already ruled on.
