---
title: "Style Profile — Scarred Recollection (Stage 4)"
created: 2026-08-22
---

# Style Profile

Sources: `styleguide-prompt.md` (canonical voice rules — the authority), `style_arbiter.py` (mechanical metrics), and the two canonical exemplar papers (rabble final `draft-1_3.md`; Husserl final `draft-2_5`). Per standing rule: voice comes from these, never inferred from working drafts (AI residue).

## Sentence habits

- Default register is the **patient expository build (B)**: each sentence earns the next; conclusions arrive prepared, not asserted. Typical sentences 20–35 words with real subordination; occasional 40+ word sustained-complex (A) sentences that stay trackable because the syntax organizes; short declaratives are rare and earned (D).
- Clauses stack by qualification and apposition, not by list. Em-dashes used for appositives (`--` in the markdown source), but never three dash-pairs in one paragraph.
- Sentence openers vary; runs of "The… The… The…" are a defect. Subordinate-clause and participial openers appear regularly ("Having moved from…", "As a *re*-perception, memory…").
- Paragraphs may end on a trailing, unresolved sentence; the ≤5-word snap ending is rationed (arbiter counts it).
- Hedging verbs actually used: "appears," "seems," "should … be conceived of as," "at first glance," "somewhat cryptically," "in general terms." Never "arguably," never "importantly/crucially" as sentence adverbs (one "crucially" appears in the Husserl final; treat as ration-of-one per paper, not a habit).
- "Thus," sentence-initial is native to the voice (both finals use it) — permitted, but not as every paragraph's engine.

## Argument moves

- Claims are introduced by **staging the movement**: grant the natural position room, then turn it with a test or consequence ("Yet…", "But trace what runs through it") — the negation lives in the turn, not in an antithesis clause.
- Objections are handled by stating them at strength in a subordinate build, then pinning the exact premise refused (the RePaper §2.2 model: "Stiegler can grant the objection its form while refusing what it assumes").
- Coinages are introduced in the first person, flatly: "I will call this formal danger inherent in habit 'overhabituation'." — the paper's own terms (scarred recollection, determinate loss, bounded plasticity) enter this way, once, and are then used without ceremony.
- Real transition sentences (verbatim from the exemplars):
  1. "The *PR* represents Hegel's attempt at solving for such a liberatory system of habits." (section-final handoff — names the next object, no signpost verb)
  2. "To understand the rabble, we should therefore trace this unbinding from its origin in civil society." (task-stated-as-tracing, not "this section will")
  3. "Having moved from the abstract identity of the flow itself to the concrete identity of memory *in* the flow, we can conceive of this process as a sinking back into affective dormancy." (participial recap that advances while orienting)

## Citation practice

- Pandoc bracket citations woven into prose: `[@key, p. N]`, `[@key, remark §410/p. 131]`, `[cf. @key, §149]`. Hegel cited by § with page (`§410/p. 131`); the PhG will be cited `[@hegelPhenomenology2018, ¶669]`; Akayesu `[@ictrAkayesu1998, ¶516]`.
- Short quotes woven into the sentence with the citation trailing; **block quotes reserved for load-bearing primary passages** (one per section at most — the §151 block in the rabble paper is the model).
- Footnotes carry substantive asides (the seven budgeted fns), never bare citations.
- Quotes reproduce the source's own italics; ellipses marked `...`.

## Terms of art

- German in italics, glossed in parentheses on first use: "sinking back (*Herabsinken*)", *Nachstiftung*, *Urstiftung*, *Geltung*, *mœurs*, *Frevel* (via Redmond's "heinous" — quote Redmond's wording, name *Frevel* once).
- Underscore italics `_text_` in all prose (standing rule); the exemplars' `*text*` is the same register — use underscores in the new draft.
- Technical terms italicized on first introduction only; **no italics for mere emphasis**.
- No Greek glosses in draft prose (standing rule).

## Blocklist (from styleguide + arbiter, enforced)

- Banned words: _delve, tapestry, nuanced, multifaceted, underscore, moreover, ultimately, thereby_.
- No summarizing endings ("In conclusion," "Thus, we see," "As we have seen").
- **Antithesis ration**: ≤1 "not X but Y"/"X, not Y"/"rather than" per ~150 words; never two consecutive paragraphs pivoting on one. This is the flagged AI-tic — prefer enacting the opposition through movement. (NB the thesis sentence itself contains "of the loss, not of the lost" — that one is load-bearing and spends the ration where it appears.)
- No dramatic openings, no triadic flourishes, no rhetorical questions, no "crucially/importantly" inflation.
- Signposting ration: ≤8 §-refs per 1000 words; no "this section asks/will…"; transitions carried by the thought.
- No paragraph-run of ≤5-word landings; vary openers; ≤2 dash-pairs per paragraph.

## Few-shot exemplars (verbatim)

**Expository (B) — rabble final:**

> The habitual reappropriation of the body is a process of *hardening*, *dulling of desire*, and subsequent acquisition of *dexterity* [@enz, remark §410/pp. 131-2]. By the repeated sensations of frost, heat, pain, etc., the habituating body becomes increasingly *indifferent* towards its environment -- the hardened body is no longer consumed by its sensations. Similarly, the soul gains an "indifference towards satisfaction; desires, urges are dulled by the habit of their satisfaction" [@enz, remark §410/p. 132]. Both of these processes result in a soul capable of remaining *indifferent* towards its body.

**Argumentative (A/B with staged turn) — Husserl final:**

> This sinking back constitutes forgetting, but crucially this sinking back does not destroy the memory according to Husserl, rather it is a loss of affective salience. Thus, the memory could in principle be re-awakened. However, this affective entropy compromises the structure of coinciding that constitutes the memory. In sinking back, memories muddle, splinter, and fuse (HUA 11:114-5). This process of decay leads to a diffuse mass of moments with little resemblance to an *actual* chain of pure self-givenness.

**Transition + coinage — rabble final:**

> If the repetitiveness of habit completely blunts the soul to biological life, it also loses its spiritual life. Habit, therefore, requires a constant tension in its habitual activity to maintain its dexterity and spiritual vitality. I will call this formal danger inherent in habit 'overhabituation'. In addition to this formal danger, Hegel discusses the danger of irrational or *bad habits*.

## Revision protocol (per styleguide §4)

Draft for content first; then tic-audit (antithesis count, snap endings, opener runs, register tags A–D); run `python3 "$VAULT/projects/Research Paper/drafts/style_arbiter.py" draft.md` and treat high antithesis/dash/signpost density AND all-short distributions as defects; revise toward balance, not brevity.

## Continuity notes for this paper

- The rabble final already handles §410 in this voice — §4's habit-materiality paragraphs should read as that paper's sibling, not its echo (no self-plagiarism; the descent fn does the linking).
- The paper's German terms are course-shared vocabulary (*Nachstiftung*, *Geltung*) — introduce via Bojanić/the seminar, not via free-floating Husserl exegesis.
- Voice check at Stage 6: the blind-test question is whether a paragraph could sit in the rabble final unnoticed.
