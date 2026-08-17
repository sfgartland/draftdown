# Citation-verification dossier — "The Matter of Appearance"

**Date:** 2026-08-17
**Draft commit:** 953e4b4
**Draft:** `drafting/draft.md`
**Total citation instances covered:** 55 (52 bracket groups; three groups carry a `cf.` second key)

**Status tally**

| Status | Count |
|---|---|
| VERIFIED | 53 |
| VERIFIED — PAGE DISCREPANCY | 2 (`@satphen, p. 26` ×2 — text is on printed p. 27) |
| FOUND-PAGE-UNCONFIRMED | 0 |
| NOT-FOUND | 0 |

**Flagged discrepancies:** 6 (see the entries marked `FLAG`). Summary at the end of the file.

## How to use this

Every citation instance in the draft has one entry below, grouped by work and ordered by page (for Kant, by A/B locator). Each entry gives you the locator as it stands in the draft, a short anchor phrase so you can find the spot in `draft.md`, whether the draft is quoting or paraphrasing, and — the point of the exercise — the **raw passage from the source PDF** that you should be able to find on that printed page. Take the book, turn to the page named in **Source page**, and match the raw block against the draft. Where the draft quotes, the quoted string is printed first and the source second, so a word-for-word comparison is a single glance. Where the draft paraphrases, read the raw block and ask whether the draft's sentence is a fair restatement. Raw blocks are transcribed from `pdftotext` output of the PDFs in `~/zotfile/Uniemner/KU Leuven/Philosophy of God/For Final Paper/`; the Marion and Kant scans are OCR, so `[sic: OCR]` marks a garbled character that is an artefact of the scan and not of the printed book. Nothing below is reconstructed from memory: every raw block was pulled out of a PDF in this session, except the Allison passage, which was rendered from the page image (that scan has no text layer) and is marked accordingly.

Note on editions: the Kant PDF is the **1929 Macmillan first printing** of the Kemp Smith translation, while `references.json` lists the 2007 Palgrave revised edition. The draft cites A/B numbers, so nothing turns on this; Kemp Smith print pages are given as a convenience and come from the 1929 printing.

---

## Marion, "The Saturated Phenomenon," in _The Visible and the Revealed_, trans. Gschwandtner (`@satphen`) — 29 instances

PDF page-to-print mapping used throughout: printed p. = PDF p. + 15 up to printed p. 39, then + 14 (the scan duplicates printed p. 39). Verified against the running feet and against the table of contents ("The Saturated Phenomenon … 18").

---

**`[@satphen, pp. 18-19]`**
- _Where in draft:_ §0, "the religious phenomenon 'amounts to an impossible phenomenon'"
- _Type:_ QUOTE
- _Draft:_ "amounts to an impossible phenomenon"
- _Source page:_ printed p. 18
- _Raw:_ "A phenomenon that is religious in the strict sense—that is, belongs to the domain of a 'philosophy of religion' distinct from the sociology, history, and psychology of religion—would have to render visible what nevertheless could not be objectivized. The religious phenomenon thus amounts to an impossible phenomenon, or at least it marks the limit from which the phenomenon in general is no longer possible."
- _Check:_ exact. The quoted words all sit on p. 18; the p. 19 half of the range covers the continuation ("Once this boundary is acknowledged…"), which is context rather than quoted matter.
- _Status:_ VERIFIED

---

**`[@satphen, p. 20]`** (in `[@satphen, p. 20; cf. @mackinlay, pp. 59-60]`)
- _Where in draft:_ §3, "just such a construal is Marion's from the outset"
- _Type:_ QUOTE
- _Draft:_ "Any phenomenon is possible that matches the finitude of the power of knowing and its requirements"
- _Source page:_ printed p. 20
- _Raw:_ "The possibility—and therefore also and especially the impossibility—of a phenomenon is ordered by the measure of the 'power of knowing,' that is, concretely, the measure of the play of intuition and of the concept within a finite mind. Any phenomenon is possible that matches the finitude of the power of knowing and its requirements,"
- _Check:_ exact word-for-word. Source ends the sentence with a comma (OCR for a full stop); draft has no terminal punctuation inside the quotation marks, so nothing to fix.
- _Status:_ VERIFIED

---

**`[@satphen, pp. 20-21]`**
- _Where in draft:_ §0, "furnish a sufficient reason, as in Leibniz"
- _Type:_ PARAPHRASE
- _Claim:_ metaphysics makes appearing conditional — either on a sufficient reason (Leibniz) or on measurement against a power of knowing (Kant).
- _Source pages:_ printed pp. 20-21
- _Raw (p. 20):_ "In this way, Kant merely confirms a decision already made by Leibniz. To be sure, the one thinks phenomenal possibility starting from a finite mind, while the other thinks it starting from an infinite (or indefinite) mind, but both lead to the same conditional possibility of the phenomenon. Indeed, metaphysics obeys the 'Great Principle… which holds that nothing is done without sufficient reason…' … As for Kant, for Leibniz the right to appear, the possibility of the phenomenon, depends on the power of knowing that implements the sufficiency of reason, which (whatever it might be) precedes what it renders possible."
- _Raw (p. 21):_ "The phenomenon attests to its lack of reason when and because it receives that reason, for it appears only under condition, as a conditional phenomenon—under the condition of what does not appear. In a metaphysical system, the possibility of appearing never belongs to what appears, nor phenomenality to the phenomenon."
- _Status:_ VERIFIED

---

**`[@satphen, p. 21]`**
- _Where in draft:_ §0, "Husserl's 'principle of all principles' seemed to promise"
- _Type:_ QUOTE (short) + PARAPHRASE
- _Draft:_ "principle of all principles"
- _Source page:_ printed p. 21
- _Raw:_ "It is this aporia that phenomenology escapes by opposing the 'principle of all principles' to the principle of sufficient reason and thus surpassing conditional phenomenality through a phenomenality without condition. The 'principle of all principles' posits that 'every originarily giving intuition [Anschauung] is a source of right [Rechtsquelle] for cognition, that everything that offers itself to us originarily in "intuition" is to be taken quite simply as it gives itself out to be, but also only within the limits in which it is given there.'"
- _Status:_ VERIFIED

---

**`[@satphen, p. 24]`** (first of two on this page)
- _Where in draft:_ §0, "free 'phenomena from the duty of rendering a sufficient reason'"
- _Type:_ QUOTE
- _Draft:_ "phenomena from the duty of rendering a sufficient reason for their appearance"
- _Source page:_ printed p. 24
- _Raw:_ "By originarily giving intuition, 'the principle of all principles' undoubtedly frees phenomena from the duty of rendering a sufficient reason for their appearance."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 24]`** (second of two)
- _Where in draft:_ §0, "Husserl reintroduces the debt by binding its givenness"
- _Type:_ PARAPHRASE
- _Claim:_ Husserl re-imposes a condition by binding givenness to a horizon and to the constituting _I_.
- _Source page:_ printed p. 24
- _Raw:_ "Moreover, the originary primacy of the _I_ maintains an essential relation with the placement of any phenomenon within the limits of a horizon. … In this way the 'principle of all principles' still presupposes that all givenness must accept the _I_ as its 'now.' The requirement of a horizon is one with that of the reduction: it is always a matter of leading phenomenological givenness back to the _I_."
- _Raw (same page, continuing):_ "But it thinks that givenness only on the basis of determinations that threaten its originary character: the horizon and the reduction."
- _Status:_ VERIFIED

---

**`[@satphen, p. 26]`** (first of two) — **FLAG: page discrepancy**
- _Where in draft:_ §1, "they stand by nature at 'a minute or zero degree'"
- _Type:_ QUOTE
- _Draft:_ "a minute or zero degree of phenomenality"
- _Source page:_ **printed p. 27**, not p. 26
- _Raw (p. 27):_ "Indeed, the ideal of adequation is realized only in those domains where the intention of signification requires merely a pure or formal intuition (e.g., space in mathematics), or even no intuition at all (e.g., empty tautology in logic) in order to be fulfilled in a phenomenon. Mathematics and formal logic offer, precisely, only an ideal object—that is, strictly speaking, an object that does not have to give itself in order to appear, in short, a minute or zero degree of phenomenality."
- _Check:_ the quoted string is exact. The page is one short. Printed p. 26 ends on "Why does Husserl compromise the return to the things themselves by investing evidence and truth with ideality?"; p. 27 opens "Answer: because the equality that Husserl maintains de jure…". I confirmed the folio position by bounding box (the running foot "26 ■ The Saturated Phenomenon" sits at the bottom of that page), so the offset is not an extraction artefact. **Suggest changing to p. 27.**
- _Status:_ VERIFIED — PAGE DISCREPANCY

---

**`[@satphen, p. 26]`** (second of two) — **FLAG: page discrepancy**
- _Where in draft:_ §1, "no sum of intuited adumbrations could ever actually fulfill"
- _Type:_ PARAPHRASE
- _Claim:_ common-law phenomena could ideally be fulfilled, but no accumulation of intuited profiles actually fulfills the intention.
- _Source pages:_ **printed pp. 27-28**, not p. 26
- _Raw (p. 27, closing lines):_ "The senses deceive, not at all through a provisional or an accidental deception, but through an inescapable weakness; even an indefinite sum of intuited outlines will never fill intention with the least real object. When it is a question of a thing, the intentional object always"
- _Raw (p. 28, first line, completing the sentence):_ "exceeds its intuitive givenness. Its presence remains to be completed by appresentation."
- _Check:_ note the translation says "outlines," not "adumbrations" — the draft's word is its own gloss, which is fine for a paraphrase but would not survive being put in quotation marks. **Suggest changing to pp. 27-28.**
- _Status:_ VERIFIED — PAGE DISCREPANCY

---

**`[@satphen, pp. 32, 43]`**
- _Where in draft:_ §1, "an excess of intuition which defeats objectification"
- _Type:_ PARAPHRASE
- _Claim:_ the saturated phenomenon is an excess of intuition that defeats objectification yet still counts as a possible appearance.
- _Source page:_ printed p. 32
- _Raw (p. 32):_ "To the phenomenon that is supposed to be poor in intuition, can one not oppose a phenomenon that is saturated with intuition? To the phenomenon that is most often characterized by a defect of intuition and therefore by a disappointment of the intentional aim and, in particular instances, by the equality between intuition and intention, why would there not correspond the possibility of a phenomenon in which intuition would give more, indeed immeasurably more, than intention ever would have intended or foreseen?"
- _Source page:_ printed p. 43
- _Raw (p. 43):_ "In the face of saturation, the _I_ most certainly experiences the disagreement between the at least potential phenomenon and the subjective conditions of its experience; consequently, the _I_ cannot constitute an object in them. But this failure to objectivize in no way implies that absolutely nothing appears: intuitive saturation, precisely inasmuch as it is invisible, intolerable, and absolute (unconditioned), imposes itself in the capacity of a phenomenon that is exceptional by excess, not by defect."
- _Status:_ VERIFIED

---

**`[@satphen, pp. 32-33]`**
- _Where in draft:_ §1, "'it is no longer intuition but the concept that is lacking'"
- _Type:_ QUOTE
- _Draft:_ "it is no longer intuition but the concept that is lacking"
- _Source page:_ printed p. 33 (the run-up is on p. 32)
- _Raw (p. 33):_ "the (lacking) intuition that leaves a (given) concept empty; at stake rather, is a failure of the (lacking) concept that leaves the (overabundantly given) intuition blind. Henceforth, it is no longer intuition but the concept that is lacking. Kant stresses this unambiguously: in the case of the aesthetic idea, the 'representation of the imagination furnishes much to think [viel zu denken veranlasst], but no determinate thought, or concept, can be adequate to it.'"
- _Check:_ exact; the draft drops the sentence-initial "Henceforth," which is standard and needs no ellipsis.
- _Status:_ VERIFIED

---

**`[@satphen, p. 34]`** (first of two)
- _Where in draft:_ §1, "These he takes as his 'guiding thread'"
- _Type:_ QUOTE
- _Draft:_ "guiding thread"
- _Source page:_ printed p. 34
- _Raw:_ "In sketching a description of the saturated phenomenon, I will take as a guiding thread the categories of the understanding established by Kant. But in order to do justice to the excess of intuition over the concept, I will use them in a negative mode."
- _Status:_ VERIFIED

---

**`[@satphen, p. 34]`** (second of two)
- _Where in draft:_ §1, "'exceeds the categories and the principles of understanding'"
- _Type:_ QUOTE
- _Draft:_ "exceeds the categories and the principles of understanding—it will therefore be invisable according to quantity, unbearable according to quality, absolute according to relation, and incapable of being looked at [irregardable] according to modality"
- _Source page:_ printed p. 34
- _Raw:_ "The saturated phenomenon exceeds the categories and the principles of understanding—it will therefore be invisable [sic: OCR shows a trailing footnote marker] according to quantity, unbearable according to quality, abso-tute [sic: OCR for 'absolute'] according to relation, and incapable of being looked at [irregardable] according to modality."
- _Check:_ exact once the two OCR artefacts are set aside. Worth eyeballing "absolute" against the printed page since the scan garbles it.
- _Status:_ VERIFIED

---

**`[@satphen, p. 36]`** (first of three)
- _Where in draft:_ §1, "he was only required to investigate the anticipation of the lowest degrees"
- _Type:_ PARAPHRASE
- _Claim:_ because Kant privileges the poor phenomenon, he treats only the lowest degrees of intensive magnitude.
- _Source page:_ printed p. 36
- _Raw:_ "Since he privileges the case of the poor phenomenon, Kant analyzes this heterogeneity only on the basis of the simplest cases: the first degrees starting from zero, imperceptible perceptions, and so on."
- _Status:_ VERIFIED

---

**`[@satphen, p. 36]`** (second of three)
- _Where in draft:_ §1, "'starting from a certain degree, the intensity'"
- _Type:_ QUOTE
- _Draft:_ "starting from a certain degree, the intensity of the real intuition exceeds all the anticipations of perception"
- _Source page:_ printed p. 36
- _Raw:_ "But in the case of a saturated phenomenon, intuition gives reality without any limitation (or, to be sure, negation). It reaches an intensive magnitude without (common) measure, such that, starting from a certain degree, the intensity of the real intuition exceeds all the anticipations of perception."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 36]`** (third of three)
- _Where in draft:_ §1, "'cannot be borne by any gaze that would measure up'"
- _Type:_ QUOTE (two fragments in one sentence)
- _Draft:_ "cannot be borne by any gaze that would measure up to it ('objectively')" … "is perceived ('subjectively') by the gaze only in the negative mode of an impossible perception"
- _Source page:_ printed p. 36
- _Raw:_ "Because the saturated phenomenon, due to the excess of intuition in it, cannot be borne by any gaze that would measure up to it ('objectively'), it is perceived ('subjectively') by the gaze only in the negative mode of an impossible perception, the mode of bedazzlement."
- _Check:_ exact; the draft splits one source sentence into two quoted fragments and supplies "it" for the source's "it is".
- _Status:_ VERIFIED

---

**`[@satphen, pp. 36-37]`**
- _Where in draft:_ §1, "Marion names this experience _bedazzlement_"
- _Type:_ CF / naming citation
- _Claim:_ the term for this experience is "bedazzlement," introduced p. 36 and developed p. 37.
- _Source page:_ printed p. 36
- _Raw (p. 36):_ "Bedazzlement characterizes what the gaze cannot bear. Not bearing does not amount to not seeing, for one must first perceive, if not see, in order to experience this incapacity to bear. It is, rather, a question of something visible that our gaze cannot bear."
- _Source page:_ printed p. 37
- _Raw (p. 37):_ "Bedazzlement thus becomes a characteristic of an intuitive intensity that goes beyond what a gaze can sustain and what can be universalized to any form of intuition."
- _Status:_ VERIFIED

---

**`[@satphen, p. 37]`** (first of three; §1)
- _Where in draft:_ §1, "'there is always a subjective maximum, the threshold'"
- _Type:_ QUOTE
- _Draft:_ "there is always a subjective maximum, the threshold of tolerance"
- _Source page:_ printed p. 37
- _Raw:_ "Even if it can undoubtedly not be defined objectively, there is always a subjective maximum, the threshold of tolerance. Bedazzlement begins when perception passes beyond its subjective maximum."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 37]`** (second of three; §2)
- _Where in draft:_ §2, "Marion accuses Kant of a 'resounding silence'"
- _Type:_ QUOTE
- _Draft:_ "resounding silence"
- _Source page:_ printed p. 37
- _Raw:_ "(a) Although it is in other respects original and true, the Kantian description of intensive magnitudes nevertheless maintains a resounding silence concerning the most characteristic notion of intensive magnitude: the maximum."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 37]`** (third of three; §4)
- _Where in draft:_ §4, "finitude is disclosed 'as much through excess'"
- _Type:_ QUOTE
- _Draft:_ "as much through excess as through lack—indeed, more through excess than through lack"
- _Source page:_ printed p. 37 (final lines)
- _Raw:_ "Or rather, measuring itself against that givenness, the gaze experiences it, sometimes in the suffering of an essential passivity, as having no measure with itself. Finitude is experienced as much through excess as through lack—indeed, more through excess than through lack."
- _Check:_ exact, including the em-dash. The draft supplies "disclosed" where the source has "experienced," but that word is outside the quotation marks.
- _Status:_ VERIFIED

---

**`[@satphen, p. 40]`** (first of two; §1)
- _Where in draft:_ §1, "a phenomenon that 'already exceeds the categories'"
- _Type:_ QUOTE
- _Draft:_ "already exceeds the categories of quantity (unforeseeable) and quality (unbearable)"
- _Source page:_ printed p. 40
- _Raw:_ "Let's suppose, for the moment, that the analogies of perception, thus reduced to a simple regulative usage, must treat a saturated phenomenon: the latter already exceeds the categories of quantity (unforeseeable) and quality (unbearable); it gives itself already as a pure event."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 40]`** (second of two; §2) — in `[@satphen, p. 40; cf. @beinggiven, p. 208]`
- _Where in draft:_ §2, "the Analogies 'do not really constitute their objects'"
- _Type:_ QUOTE
- _Draft:_ "do not really constitute their objects, but instead express subjective needs of the understanding"
- _Source page:_ printed p. 40
- _Raw:_ "Within the analytic of principles Kant's predicament culminates in the strange employment of principles whose use remains purely 'regulative,' which can be understood in only one sense: the analogies of experience do not really constitute their objects, but instead express subjective needs of the understanding."
- _Check:_ exact. See the `@beinggiven, p. 208` entry below — Kosky's _Being Given_ renders the same sentence with "state" rather than "express," so if you ever re-anchor the quote to _Being Given_ the wording changes.
- _Status:_ VERIFIED

---

**`[@satphen, p. 43]`** (first of two; §2)
- _Where in draft:_ §2, "'could neither be reduced to the conditions of experience'"
- _Type:_ QUOTE
- _Draft:_ "could neither be reduced to the conditions of experience, and thus to the _I_ who sets them, nor thereby forego appearing"
- _Source page:_ printed p. 43
- _Raw:_ "To define the saturated phenomenon as incapable of being looked at [irregardable] amounts to envisioning the possibility of a phenomenon imposing itself with such an excess of intuition that it could neither be reduced to the conditions of experience, and thus to the _I_ who sets them, nor thereby forego appearing."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 43]`** (second of two; §3)
- _Where in draft:_ §3, "it appears 'in spite of and in disagreement'"
- _Type:_ QUOTE
- _Draft:_ "in spite of and in disagreement with the conditions of possibility for experience"
- _Source page:_ printed p. 43
- _Raw:_ "Under what figure, then, would it appear? It appears in spite of and in disagreement with the conditions of possibility for experience, namely, by imposing an impossible experience (if not already an experience of the impossible). Of the saturated phenomenon only a counter-experience would be possible."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@satphen, p. 44]`**
- _Where in draft:_ §4, "the _I_, which 'experiences itself as constituted by'"
- _Type:_ QUOTE
- _Draft:_ "experiences itself as constituted by"
- _Source page:_ printed p. 44
- _Raw:_ "The paradox not only suspends the phenomenon's relation of subjection to the _I_, it actually inverts that relation. Far from being able to constitute this phenomenon, the _I_ experiences itself as constituted by it. It is constituted and no longer constituting because it no longer has at its disposal any dominant point of view over the intuition that overwhelms it."
- _Raw (same page, closing):_ "…leaves the durable trace of its opening only in the _me_ that finds itself, almost in spite of itself, constituted by what it receives."
- _Check:_ exact. The draft's completion "what it receives" is its own, but it matches the source's own phrasing at the foot of the same page.
- _Status:_ VERIFIED

---

**`[@satphen, pp. 45-46]`** (first of three; §0)
- _Where in draft:_ §0, "a phenomenon that appears only from itself"
- _Type:_ PARAPHRASE
- _Claim:_ Revelation is the ultimate figure of the saturated phenomenon, defined as appearing purely from itself.
- _Source pages:_ printed pp. 45-46 (the sentence spans the page break)
- _Raw (p. 45, closing):_ "On the contrary, it indicates the coherent and conceptual fulfillment of the most operative definition of the phenomenon; it alone truly appears as itself, of itself, and starting from itself, since it alone appears without the limits of a horizon and without reduction to an _I_. I will therefore call this appearance that is purely of itself and starting from itself, this"
- _Raw (p. 46, opening):_ "phenomenon that does not subject its possibility to any preliminary determination, a 'revelation.' And I insist that here it is purely and simply a matter of the phenomenon taken in its fullest meaning."
- _Status:_ VERIFIED

---

**`[@satphen, pp. 45-46]`** (second of three; §1)
- _Where in draft:_ §1, "the promise of a phenomenon given by its own right"
- _Type:_ PARAPHRASE
- _Claim:_ it is being unbound by the conditions of appearing that yields a phenomenon appearing by its own right.
- _Source page:_ printed p. 45
- _Raw:_ "Yet the saturated phenomenon, inasmuch as it is unconditioned by a horizon and irreducible to an _I_, lays claim to a possibility that is freed from these two conditions. It therefore contradicts and exceeds the 'principle of all principles.' … Because it gives itself without condition or restraint, the saturated phenomenon offers the paradigm of the phenomenon without reserve."
- _Status:_ VERIFIED

---

**`[@satphen, pp. 45-46]`** (third of three; §4)
- _Where in draft:_ §4, "'the possibility that surpasses the very conditions'"
- _Type:_ QUOTE
- _Draft:_ "the possibility that surpasses the very conditions of possibility"
- _Source page:_ printed p. 45
- _Raw:_ "Thus, following the guiding thread of the saturated phenomenon, phenomenology finds its ultimate possibility; not only the possibility that surpasses actuality, but the possibility that surpasses the very conditions of possibility, the possibility of unconditioned possibility—in other words, the possibility of the impossible, the saturated phenomenon."
- _Check:_ exact. The quoted string is wholly on p. 45; the range to 46 is harmless but p. 45 alone would be tighter.
- _Status:_ VERIFIED

---

**`[@satphen, p. 47]`** (first of two; §1)
- _Where in draft:_ §1, "'precisely because the shortage of intuition authorizes'"
- _Type:_ QUOTE
- _Draft:_ "precisely because the shortage of intuition authorizes comprehension, foresight, and reproduction"
- _Source page:_ printed p. 47
- _Raw:_ "(b) Common-law phenomena, whose signification (aimed at by intention) can ideally receive an adequate intuitive fulfillment but that, right at the start and most of the time, do not reach such fulfillment. In these first two domains, the constitution of objects is rendered possible precisely because the shortage of intuition authorizes comprehension, foresight, and reproduction."
- _Check:_ exact. This raw block also independently supports the "common-law phenomena" paraphrase currently cited to p. 26 (see the second p. 26 entry) — you may prefer to fold that citation into p. 47.
- _Status:_ VERIFIED

---

**`[@satphen, p. 47]`** (second of two; §4)
- _Where in draft:_ §4, "whose intelligibility 'demands that one turn to hermeneutics'"
- _Type:_ QUOTE
- _Draft:_ "demands that one turn to hermeneutics"
- _Source page:_ printed p. 47
- _Raw:_ "(i) First, pure historical events: by definition nonrepeatable, most often they occur without having been foreseen. Since through an excess of intuitive given they escape objectivation, their intelligibility excludes comprehension and demands that one turn to hermeneutics. Intuitive saturation surpasses a single horizon and imposes multiple hermeneutics within several horizons."
- _Check:_ exact.
- _Status:_ VERIFIED

---

## Kant, _Critique of Pure Reason_, trans. Norman Kemp Smith (`@krv`) — 16 instances

Kemp Smith print page = PDF page − 22 throughout (verified against the table of contents: "Analogies of Experience … 208"). The scan is the 1929 Macmillan printing. The marginal A/B numbers appear in the extraction but are sometimes garbled by OCR; where that happens it is noted.

---

**`[@krv, A158/B197]`** (first of two; §2)
- _Where in draft:_ §2, "'the conditions of the possibility of experience in general'"
- _Type:_ QUOTE
- _Draft:_ "the conditions of the possibility of experience in general are likewise conditions of the possibility of the objects of experience"
- _Source page:_ Kemp Smith p. 194 (marginals B 197 and A 158 both printed on this page)
- _Raw:_ "The highest principle of all synthetic judgments is therefore this: every object stands under the necessary conditions of synthetic unity of the manifold of intuition in a possible experience. Synthetic a priori judgments are thus possible when we relate the formal conditions of a priori intuition, the synthesis of imagination and the necessary unity of this synthesis in a transcendental apperception, to a possible empirical knowledge in general. We then assert that the conditions of the possibility of experience in general are likewise conditions of the possibility of the objects of experience, and that for this reason they have objective validity in a synthetic a priori judgment."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@krv, A158/B197]`** (second of two; §3)
- _Where in draft:_ §3, "a subjective condition is transcendental only insofar"
- _Type:_ PARAPHRASE
- _Claim:_ the highest principle sets the standard — a subjective condition counts as transcendental only insofar as it carries objective validity for objects of possible experience.
- _Source page:_ Kemp Smith p. 194
- _Raw:_ (same block as above; the load-bearing clause is) "…and that for this reason they have objective validity in a synthetic a priori judgment."
- _Raw (same page, immediately preceding):_ "this latter [type of synthesis], as knowledge a priori, can possess truth, that is, agreement with the object, only in so far as it contains nothing save what is necessary to synthetic unity of experience in general."
- _Status:_ VERIFIED

---

**`[@krv, A160-161/B199-200]`**
- _Where in draft:_ §2, "Kant divides these principles into two classes"
- _Type:_ PARAPHRASE
- _Claim:_ the principles divide into mathematical and dynamical; the mathematical concern the mere intuition of an appearance.
- _Source page:_ Kemp Smith p. 196 (marginals B 200 and A 161 both printed on this page)
- _Raw:_ "In the application of pure concepts of understanding to possible experience, the employment of their synthesis is either mathematical or dynamical; for it is concerned partly with the mere intuition of an appearance in general, partly with its existence. The a priori conditions of intuition are absolutely necessary conditions of any possible experience; those of the existence of the objects of a possible empirical intuition are in themselves only accidental. The principles of mathematical employment will therefore be unconditionally necessary, that is, apodeictic. Those of dynamical employment will also indeed possess the character of a priori necessity, but only under the condition of empirical thought in some experience, therefore only mediately and indirectly."
- _Raw (same page, the table):_ "1 Axioms of intuition. 2 Anticipations of perception. 3 Analogies of experience. 4 Postulates of empirical thought in general."
- _Status:_ VERIFIED

---

**`[@krv, B207]`**
- _Where in draft:_ §2, "the Anticipations of Perception, states"
- _Type:_ QUOTE
- _Draft:_ "In all appearances, the real that is an object of sensation has intensive magnitude, that is, a degree"
- _Source page:_ Kemp Smith p. 201 (marginal B 207 printed at the head of the page)
- _Raw:_ "ANTICIPATIONS OF PERCEPTION / In all appearances, the real that is an object of sensation has intensive magnitude, that is, a degree."
- _Check:_ exact — this is the B-edition formula. Note the A-edition version is printed in the footnote on the same page and reads differently: "The principle which anticipates all perceptions, as such, is as follows: In all appearances sensation, and the real which corresponds to it in the object (realitas phaenomenon), has an intensive magnitude, that is, a degree." The draft quotes the B version and cites B207, which is consistent.
- _Status:_ VERIFIED

---

**`[@krv, B207-208]`**
- _Where in draft:_ §1, "it has an intensive magnitude, that is, a degree"
- _Type:_ PARAPHRASE
- _Claim:_ the subject can anticipate one thing a priori about the matter of sensation — that it has a degree — which is what lets intuition fall under the categories of quality.
- _Source pages:_ Kemp Smith pp. 201-202 (marginal B 208 on p. 201)
- _Raw (p. 201):_ "Appearances contain in addition to intuition the matter for some object in general (whereby something existing in space or time is represented); they contain, that is to say, the real of sensation as merely subjective representation, which gives us only the consciousness that the subject is affected… Now from empirical consciousness to pure consciousness a graduated transition is possible, the real in the former completely vanishing and a merely formal a priori consciousness of the manifold in space and time remaining."
- _Raw (p. 202):_ "Corresponding to this intensity of sensation, an intensive magnitude, that is, a degree of influence on the sense [i.e. on the special sense involved], must be ascribed to all objects of perception, in so far as the perception contains sensation."
- _Status:_ VERIFIED

---

**`[@krv, A166-167/B209]`**
- _Where in draft:_ §2, "sensation … 'is just that element which cannot be anticipated'"
- _Type:_ QUOTE
- _Draft:_ "is just that element which cannot be anticipated"
- _Source page:_ Kemp Smith p. 202 (marginals A 167 and B 209 both printed on this page)
- _Raw:_ "But as there is an element in the appearances (namely, sensation, the matter of perception) which can never be known a priori and which therefore constitutes the distinctive difference between empirical and a priori knowledge, it follows that sensation is just that element which cannot be anticipated."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@krv, A169/B211]`**
- _Where in draft:_ §2, "'an intensive magnitude which can always be diminished'"
- _Type:_ QUOTE (two fragments)
- _Draft:_ "an intensive magnitude which can always be diminished" … "a continuity of possible realities"
- _Source page:_ Kemp Smith p. 203 (marginals A 169 and B 211 both printed on this page)
- _Raw:_ "Every sensation, therefore, and likewise every reality in the [field of] appearance, however small it may be, has a degree, that is, an intensive magnitude which can always be diminished. Between reality and negation there is a continuity of possible realities and of possible smaller perceptions."
- _Check:_ both fragments exact. The draft's frame "with 'a continuity of possible realities' running between reality and negation" reproduces the source's own "Between reality and negation" correctly.
- _Status:_ VERIFIED

---

**`[@krv, A176/B217-218]`** (first of two)
- _Where in draft:_ §2, "Anything beyond this a priori form 'has to be left to experience'"
- _Type:_ QUOTE
- _Draft:_ "has to be left to experience"
- _Source page:_ Kemp Smith p. 208 (marginals A 176 and B 218 both printed on this page)
- _Raw:_ "Consequently, though all sensations as such are given only a posteriori, their property of possessing a degree can be known a priori. It is remarkable that of magnitudes in general we can know a priori only a single quality, namely, that of continuity, and that in all quality (the real in appearances) we can know a priori nothing save [in regard to] their intensive quantity, namely that they have degree. Everything else has to be left to experience."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@krv, A176/B217-218]`** (second of two)
- _Where in draft:_ §2, "empirical consciousness 'can in inner sense be raised'"
- _Type:_ QUOTE
- _Draft:_ "can in inner sense be raised from 0 to any higher degree"
- _Source page:_ Kemp Smith p. 208 (a few lines above the previous block; marginal A 176 sits alongside)
- _Raw:_ "But the real, which corresponds to sensations in general, as opposed to negation = 0, represents only that something the very concept of which includes being, and signifies nothing but the synthesis in an empirical consciousness in general. Empirical consciousness can in inner sense be raised from 0 to any higher degree, so that a certain extensive magnitude of intuition, as for instance of illuminated surface, may excite as great a sensation as the combined aggregate of many such surfaces less illuminated."
- _Check:_ exact. (The OCR renders every zero in this passage as a lower-case "o"; the printed book has "0", which is what the draft has.)
- _Status:_ VERIFIED

---

**`[@krv, A178/B220-221]`**
- _Where in draft:_ §2, "concern not the appearance in its intuition but its existence"
- _Type:_ PARAPHRASE
- _Claim:_ the dynamical principles concern the existence of appearances and their relations to one another, not the synthesis of their intuition.
- _Source page:_ Kemp Smith p. 210 (marginals A 178 and B 221 both printed on this page)
- _Raw:_ "These principles have this peculiarity, that they are not concerned with appearances and the synthesis of their empirical intuition, but only with the existence of such appearances and their relation to one another in respect of their existence. … The existence of appearances cannot, however, be thus known a priori; and even granting that we could in any such manner contrive to infer that something exists, we could not know it determinately, could not, that is, anticipate the features through which its empirical intuition is distinguished from other intuitions."
- _Status:_ VERIFIED

---

**`[@krv, A178-179/B221-222]`** (first of two; §2 on constitutivity)
- _Where in draft:_ §2, "a failure of these principles would not be a deficient appearance"
- _Type:_ PARAPHRASE
- _Claim:_ the mathematical principles are constitutive of appearances — they bear on the possibility of appearance as such, not on its adequacy.
- _Source page:_ Kemp Smith p. 210 (marginal A 179 on this page)
- _Raw:_ "The two previous principles, which, as justifying the application of mathematics to appearances, I entitled the mathematical, referred to the possibility of appearances, and taught how, alike as regards their intuition and the real in their perception, they can be generated according to rules of a mathematical synthesis. Both principles justify us in employing numerical magnitudes, and so enable us to determine appearance as magnitude. For instance, I can determine a priori, that is, can construct, the degree of sensations of sunlight by combining some 200,000 illuminations of the moon. These first principles may therefore be called constitutive."
- _Note:_ Kant says the mathematical principles "referred to the possibility of appearances"; the draft's stronger gloss ("not an appearance at all") is an inference from that, not a phrase in the text. Worth a look if you want the citation to carry the full weight.
- _Status:_ VERIFIED

---

**`[@krv, A178-179/B221-222]`** (second of two; §2 on the regulative status)
- _Where in draft:_ §2, "the fragment 'cannot be constructed'" / "Because they construct nothing, they remain _regulative_"
- _Type:_ QUOTE (two words) + PARAPHRASE
- _Draft:_ "cannot be constructed"
- _Source page:_ Kemp Smith p. 210 (marginal B 222 on this page)
- _Raw:_ "It stands quite otherwise with those principles which seek to bring the existence of appearances under rules a priori. For since existence cannot be constructed, the principles can apply only to the relations of existence, and can yield only regulative principles. We cannot, therefore, expect either axioms or anticipations."
- _Check:_ the two quoted words are exact. **FLAG (minor):** Kemp Smith reads "the principles can apply only," not "these principles can apply only" — relevant only if you ever expand the quotation.
- _Status:_ VERIFIED

---

**`[@krv, A180/B222-223]`**
- _Where in draft:_ §2, "the label names their kind of evidence, not a lesser certainty"
- _Type:_ PARAPHRASE
- _Claim:_ "regulative" marks a difference in the nature of the evidence, not a weaker certainty.
- _Source page:_ Kemp Smith p. 211 (marginals A 180 and B 223 both printed on this page)
- _Raw:_ "An analogy of experience is, therefore, only a rule according to which a unity of experience may arise from perception. It does not tell us how mere perception or empirical intuition in general itself comes about. It is not a principle constitutive of the objects, that is, of the appearances, but only regulative. The same can be asserted of the postulates of empirical thought in general… They are merely regulative principles, and are distinguished from the mathematical, which are constitutive, not indeed in certainty — both have certainty a priori — but in the nature of their evidence, that is, as regards the character of the intuitive (and consequently of the demonstrative) factors peculiar to the latter."
- _Check:_ this is as close to a direct textual warrant as the paraphrase could want.
- _Status:_ VERIFIED

---

**`[@krv, A216/B263]`**
- _Where in draft:_ §3, "'no unity of experience, and therefore no determination'"
- _Type:_ QUOTE
- _Draft:_ "no unity of experience, and therefore no determination of objects in it, would be possible"
- _Source page:_ Kemp Smith p. 237 (the marginal on this page is OCR-garbled, but B 264 / A 217 are printed a few lines further down, placing this passage at A216/B263)
- _Raw:_ "Our analogies therefore really portray the unity of nature in the connection of all appearances under certain exponents which express nothing save the relation of time (in so far as time comprehends all existence) to the unity of apperception — such unity being possible only in synthesis according to rules. Taken together, the analogies thus declare that all appearances lie, and must lie, in one nature, because without this a priori unity no unity of experience, and therefore no determination of objects in it, would be possible."
- _Check:_ exact.
- _Status:_ VERIFIED

---

**`[@krv, A226/B273]`**
- _Where in draft:_ §3, "'were our senses more refined'"
- _Type:_ QUOTE (two fragments)
- _Draft:_ "were our senses more refined, come also in an experience upon the immediate empirical intuition of it" … "[t]he grossness of our senses does not in any way decide the form of possible experience in general"
- _Source page:_ Kemp Smith p. 243 (marginals B 273 and A 226 both printed on this page)
- _Raw:_ "Thus from the perception of the attracted iron filings we know of the existence of a magnetic matter pervading all bodies, although the constitution of our organs cuts us off from all immediate perception of this medium. For in accordance with the laws of sensibility and the context of our perceptions, we should, were our senses more refined, come also in an experience upon the immediate empirical intuition of it. The grossness of our senses does not in any way decide the form of possible experience in general."
- _Check:_ both fragments exact. (The extraction shows a stray footnote-marker "5" between "experience" and "upon"; that is a footnote reference in the printed text, not an interpolation.)
- _Status:_ VERIFIED

---

**`[@krv, A664/B692]`** (in `[@krv, A664/B692; cf. @friedman, pp. 78-79]`)
- _Where in draft:_ §2, "the dynamical principles are 'constitutive in respect of experience'"
- _Type:_ QUOTE
- _Draft:_ "constitutive in respect of experience"
- _Source page:_ Kemp Smith p. 546 (the marginal is OCR-garbled here, but B 693 is printed further down the same page, placing this passage at A664/B692; Friedman independently cites the passage as A664/B692 — see the Friedman entry)
- _Raw:_ "In the Transcendental Analytic we have distinguished the dynamical principles of the understanding, as merely regulative principles of intuition, from the mathematical, which, as regards intuition, are constitutive. None the less these dynamical laws are constitutive in respect of experience, since they render the concepts, without which there can be no experience, possible a priori. But principles of pure reason can never be constitutive in respect of empirical concepts, for since no schema of sensibility corresponding to them can ever be given, they can never have an object in concreto."
- _Check:_ exact.
- _Status:_ VERIFIED

---

## Marion, _Being Given: Toward a Phenomenology of Givenness_, trans. Kosky (`@beinggiven`) — 4 instances

PDF page-to-print mapping: printed p. = PDF p. − 34 up to printed p. 199, then − 35 (the scan duplicates printed p. 199). Verified against the running heads.

---

**`[@beinggiven, pp. 205-206]`**
- _Where in draft:_ §3, "the sustainable degree, Marion concedes, 'varies with'"
- _Type:_ QUOTE
- _Draft:_ "varies with the scope of each gaze"
- _Source page:_ printed p. 205 (final lines; the sentence's tail runs onto p. 206)
- _Raw (p. 205):_ "Bedazzlement thus becomes a characteristic that can be universalized to every form of the intuition of an intensity surpassing the degree that a gaze can sustain. No doubt this degree varies with the scope of each gaze (which I have not calibrated here), but the aim always ends up reaching its"
- _Raw (p. 206, completing):_ "fulfillment."
- _Check:_ exact. The quoted words are wholly on p. 205; the range to 206 covers the sentence's completion.
- _Status:_ VERIFIED

---

**`[@beinggiven, p. 206]`**
- _Where in draft:_ §3, "the threshold of tolerance as only marking the point"
- _Type:_ QUOTE
- _Draft:_ "beyond which what is seen is no longer constituted as an object within a finite horizon"
- _Source page:_ printed p. 206
- _Raw:_ "(a) The Kantian description of intensive magnitudes, however original and to the point, massively privileges the degree zero in order to maintain a resounding silence about the notion most characteristic of intensive magnitude—the maximum. For even if it cannot be defined universally, for each gaze and in each case, there is always a maximum, a threshold of tolerance beyond which what is seen is no longer constituted as an object within a finite horizon. Bedazzlement begins when perception crosses its tolerable maximum."
- _Check:_ exact. Note this _Being Given_ formulation is materially stronger for the draft's argument than the parallel sentence in `@satphen, p. 37`, which lacks the "no longer constituted as an object" clause.
- _Status:_ VERIFIED

---

**`[@beinggiven, p. 208]`** (in `[@satphen, p. 40; cf. @beinggiven, p. 208]`)
- _Where in draft:_ §2, "the Analogies 'do not really constitute their objects'"
- _Type:_ CF
- _Claim:_ _Being Given_ makes the same point about the analogies as `@satphen, p. 40`.
- _Source page:_ printed p. 208
- _Raw:_ "Kant's predicament culminates with this strange use, in the analytic of principles, of principles whose usage remains purely 'regulative,' which can be understood in only one sense: the analogies of experience do not really constitute their objects, but state the subjective needs of the understanding."
- _Check:_ **FLAG (minor):** Kosky renders the clause with "but state the subjective needs," where Gschwandtner's `@satphen` has "but instead express subjective needs." The draft's quotation marks correctly follow `@satphen`, and `@beinggiven` is only a `cf.` — so this is correct as it stands, but do not swap the primary citation without changing the wording.
- _Status:_ VERIFIED

---

**`[cf. @beinggiven, p. 248]`**
- _Where in draft:_ §4, "a phenomenology of reception, and not a counter-transcendental"
- _Type:_ CF
- _Claim:_ Marion's own positive position is a phenomenology of the receiver rather than a counter-transcendental philosophy.
- _Source page:_ printed p. 248 — this is the Book V opening page, "§25 The Aporias of the 'Subject' / From the Subject to the Receiver" (no running head, so confirm by the section title)
- _Raw:_ "The phenomenon gives itself and shows itself only by confirming itself as a 'self'; and this 'self' is attested only counter to every exclusively transcendental claim of the _I_. For the 'self' of the phenomenon in person to recover initiative in its own phenomenality, we are obliged to redefine the _I_ according to the guiding thread of its anamorphosis (§13), as well as its mere witness (§22). This change would lead to confusion, indeed would lead us to stray into the most trivial psychologism, if it were not governed strictly by the very phenomenality that the 'self' renders to the phenomenon."
- _Raw (p. 249, immediately following, for the "receiver" term):_ "for both must be understood on the basis of the emergence of a function of pure receiver of givenness. … It no longer stands in a relation of possession to the phenomenon, but in a purely receiving relation."
- _Check:_ p. 248 carries the "counter to every exclusively transcendental claim of the _I_" formulation; the word "receiver" itself first does its work on the same page's section title and then on p. 249. Consider `pp. 248-249` if you want the "receiver" term inside the range.
- _Status:_ VERIFIED

---

## Marion, "The Banality of Saturation," in _The Essential Writings_ (`@banality`) — 2 instances

---

**`[@banality, p. 149]`**
- _Where in draft:_ §3, "Marion reads as a restriction"
- _Type:_ QUOTE
- _Draft:_ "nothing suggests that the possibility of experience should be equivalent to the possibility of experiencing objects"
- _Source page:_ printed p. 149
- _Raw:_ "The issue is precisely to decide whether the conditions for the experience of objects are always and at the same time the conditions for all experience in general, or whether, by contrast, experience can sometimes (indeed, banally) cross the conditions of objectification. In other words, nothing suggests that the possibility of experience should be equivalent to the possibility of experiencing objects or to what a transcendental subject can synthesize, constitute, and maintain in an objective condition. That experience might also contradict the conditions for the possibility of objects means only this: experience does not always or only give access to objects, but also possibly to nonobjective phenomena."
- _Check:_ exact; the draft cuts before "or to what a transcendental subject can synthesize," which needs no ellipsis at a clause boundary but you may prefer one.
- _Status:_ VERIFIED

---

**`[@banality, p. 153]`**
- _Where in draft:_ §3, "he refuses this paper's sorting"
- _Type:_ QUOTE
- _Draft:_ "One cannot play on the opposition between a transcendental 'subject' and an empirical 'me'"
- _Source page:_ printed p. 153
- _Raw:_ "(2) A fortiori, one cannot play on the opposition between a transcendental 'subject' and an empirical 'me.' This is so first because the givenness of the phenomenon (which renders it nonobjective, but perhaps also determines it even when it seems objective) makes it always come upon me, by its own advent [arrivage], before, without, or counter to the conditions for possibility that the transcendental instance would impose on it. In principle, a phenomenology of the given frees (or tries to free) the phenomenon from all transcendental subjection."
- _Check:_ **FLAG:** the draft drops the source's "(2) A fortiori," and silently promotes the source's lower-case "one" to a capital "One". Either mark the change — "[O]ne cannot play…" — or open the quotation at "A fortiori, one cannot play…". The rest of the string is exact.
- _Status:_ VERIFIED

---

## Allison, _Kant's Transcendental Idealism: An Interpretation and Defense_, revised and enlarged ed. (2004) (`@allison`) — 1 instance

---

**`[@allison, p. 12]`**
- _Where in draft:_ §3, "the example of the eye's selective receptivity to wavelengths"
- _Type:_ PARAPHRASE
- _Claim:_ empirical conditions of perception (the eye's sensitivity band) are not transcendental conditions, because they lack objective validity / an objectivating function.
- _Source page:_ printed p. 12, chapter "The Nature of Transcendental Idealism"
- _Raw:_ "critics intent on denying any link between conditions of cognition and Kant's idealism point to empirical examples, such as the fact that our eyes can perceive things only if they reflect light of a certain wavelength. … All of this is certainly true, but beside the point. Conditions of this sort are not epistemic in the relevant sense, because they have no objective validity or objectivating function."
- _Provenance:_ this scan has no text layer (`pdftotext` returns nothing), so the transcript above comes from rendering the page as an image in a prior session, not from text extraction in this one. Treat it as verified-from-page-image and re-check against the printed book if you want belt and braces.
- _Status:_ VERIFIED (from page image, prior session)

---

## Friedman, "Regulative and Constitutive," _The Southern Journal of Philosophy_ (`@friedman`) — 1 instance

Note: the PDF's own header reads "The Southern Journal of Philosophy (1991) Volume XXX, Supplement," which matches `references.json` (1991); the filename says 1992.

---

**`[cf. @friedman, pp. 78-79]`**
- _Where in draft:_ §2, "Kant makes amply clear that the dynamical principles are 'constitutive in respect of experience'"
- _Type:_ CF
- _Claim:_ the secondary literature confirms that "regulative" for the dynamical principles is compatible with their being constitutive of experience.
- _Source pages:_ printed pp. 78-79
- _Raw (p. 78):_ "The problem, it will be recalled, is that Kant says in the Critique of Pure Reason that the dynamical concepts and principles (the analogies of experience governing substance, causality, and community; the postulates of empirical thought governing possibility, actuality, and necessity) are merely regulative, and it then becomes obscure how the supposedly constitutive procedure of the understanding really differs from the regulative use of reason (or reflective judgement). At the end of the section on the regulative use of reason in the Appendix to the Transcendental Dialectic Kant clarifies his point:"
- _Raw (pp. 78-79, the block quotation Friedman then gives, cited by him as A664/B692):_ "In the Transcendental Analytic we have distinguished, among the principles of the understanding, the dynamical [principles], as mere regulative principles of intuition, from the mathematical [principles], which are constitutive with respect to intuition. In spite of this, the dynamical laws in question are nonetheless constitutive with respect to experience, in that they make the concepts without which no experience takes place possible a priori."
- _Raw (p. 79, Friedman's gloss):_ "Kant's solution to our problem is thus to distinguish two senses of constitutivity. The mathematical concepts and principles (of quantity and quality) are constitutive with respect to intuition. The dynamical concepts and principles are constitutive with respect to experience but only regulative with respect to intuition. The ideas of reason, on the other hand, are not even constitutive with respect to experience: they are purely regulative."
- _Check:_ this is exactly the distinction the draft leans on, and Friedman independently anchors it at A664/B692 — which corroborates the `@krv` locator in the same bracket.
- _Status:_ VERIFIED

---

## Mackinlay, _Interpreting Excess: Jean-Luc Marion, Saturated Phenomena, and Hermeneutics_ (`@mackinlay`) — 1 instance

Printed page numbers appear as "PAGE nn" stamps at the foot of each PDF page.

---

**`[cf. @mackinlay, pp. 59-60]`**
- _Where in draft:_ §3, "just such a construal is Marion's from the outset"
- _Type:_ CF
- _Claim:_ commentators read Marion as treating Kant's conditions as an artificial constraint imposed on phenomenality by the subject.
- _Source pages:_ printed pp. 59-60
- _Raw (p. 59):_ "Marion introduces his theory of saturated phenomena in the fourth book of Being Given by analyzing the constraints imposed on phenomenality by the metaphysics of Kant and Leibniz, and by the phenomenology of Husserl. He uses this critical study to distinguish his own theory from theirs, and to clarify his concept of saturation. However, he is not always fair in his criticisms of these thinkers, and some of his interpretations of their theories are quite problematic."
- _Raw (p. 60):_ "He concludes that this postulate implies that the possibility and impossibility of phenomena are determined by 'the finitude of the power of knowledge and its requirements' (BG 181/254). Marion believes that this is an artificial constraint on the range of possibilities of phenomenality, and that the possibilities of phenomenality should be determined by phenomena themselves, rather than by the subject."
- _Raw (p. 60, continuing):_ "Marion is correct in portraying the Kantian ego as active and constituting. He is also correct in seeing the kind of possibility described in Kant's postulate as being dependent upon the subject. His rejection of the way in which Kant determines possibility indicates the reassigning of prerogative that Marion seeks to accomplish by means of saturated phenomena."
- _Status:_ VERIFIED

---

## Janicaud, "The Theological Turn of French Phenomenology," in _Phenomenology and the "Theological Turn": The French Debate_ (`@janicaud`) — 1 instance

---

**`[-@janicaud, p. 65]`**
- _Where in draft:_ footnote `[^janicaud-verdict]` (attached at the end of §4, "no longer in his negative reading of Kant's Anticipations")
- _Type:_ PARAPHRASE — but see the flag
- _Draft:_ "Janicaud [-@janicaud, p. 65] argues that pure givenness, in grounding itself, restores _metaphysica specialis_ and its favourite trick, autofoundation."
- _Source page:_ printed p. 65 (chapter "Veerings"; the recto running head reads "VEERINGS 65")
- _Raw:_ "In fact, Marion's end point is clear, and its phenomenological emptiness can be explained only by a double reference, which the acute reader of his texts recognizes: to the problematic of the overcoming of ontology (or metaphysics), and to the properly theological or spiritual dimension. It is the running together of these two schemas under the cover of phenomenology that is contested here. Not only does this strategy afford itself no few rhetorical facilities, but it leads us back to an autosufficiency (pure givenness 'gives itself'!) that restores metaphysica specialis—and its favorite trick, autofoundation—rather than giving it the boot."
- _Check:_ **FLAG (the substantive one):** the footnote reproduces the source's second half almost word for word — "restores _metaphysica specialis_ and its favourite trick, autofoundation" against "restores metaphysica specialis—and its favorite trick, autofoundation" — with no quotation marks. The only differences are the dropped em-dash, the dropped "and", and the British respelling "favourite" for the source's American "favorite". Either put the borrowed clause in quotation marks (in which case the spelling must revert to "favorite," since it is inside a quotation of a published translation) or re-word the paraphrase so it is no longer tracking the source's phrasing. As it stands the sentence sits in the gap between paraphrase and unmarked quotation.
- _Status:_ VERIFIED (source sentence confirmed by extraction in this session, independently of the transcript supplied for the task)

---

## Flagged items — summary

1. **`@satphen, p. 26` ×2 (§1)** — both passages are on printed **p. 27** (the second running onto p. 28). Off by one. Suggested: p. 27 for the "minute or zero degree of phenomenality" quote; pp. 27-28 (or p. 47) for the common-law/fulfillment paraphrase.
2. **`@banality, p. 153` (§3)** — the quotation drops "A fortiori," and silently capitalises "one" to "One". Mark the change or start the quotation earlier.
3. **`[^janicaud-verdict]` (footnote)** — near-verbatim reproduction of Janicaud p. 65 without quotation marks; also respells the source's "favorite" as "favourite". Needs either quotation marks (with "favorite" restored) or genuine re-wording.
4. **`@satphen, p. 26` second instance** — the draft's word "adumbrations" is its own; Gschwandtner's translation has "outlines". Fine inside a paraphrase, not quotable.
5. **`@beinggiven, p. 208` (cf.)** — Kosky has "but state the subjective needs" where the quoted `@satphen, p. 40` has "but instead express subjective needs". The draft quotes `@satphen`, so it is correct as it stands; do not re-anchor the quotation to `@beinggiven` without changing the wording.
6. **`@krv, A178-179/B221-222` (§2)** — the two-word quote "cannot be constructed" is exact, but Kemp Smith's full sentence reads "the principles can apply only", not "these principles". Also note that Kant's own claim at A178-179 is that the mathematical principles "referred to the possibility of appearances"; the draft's gloss "not an appearance at all" is an inference beyond the printed words.

**Non-flags worth knowing:** the Kant PDF is the 1929 Macmillan printing of Kemp Smith, not the 2007 Palgrave listed in `references.json` (immaterial, since the draft cites A/B numbers); the Marion `@satphen` scan duplicates printed p. 39 and garbles "absolute" as "abso-tute" at p. 34, so verify that one word against the printed book; the `@beinggiven` scan duplicates printed p. 199.
