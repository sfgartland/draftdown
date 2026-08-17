# Citation and quotation audit — *What the Internet Institutes*

**Audit date:** 2026-08-09  
**Draft audited:** `working-draft-repaper.md`  
**Snapshot:** 252 lines; SHA-256 `88eb91e9d826391fd04f83166f402ac946b080108d1ff40f5df4ecf097e2f5bd`  
**Coverage:** 72 citation clusters, 76 citation-key uses, 27 distinct citation keys (all resolved in `repaper-bibliography.bib`), every source-attributed quotation, and every other use of double quotation marks in the snapshot.  
**Method:** direct comparison with the cited editions wherever a quotation or edition-specific locator occurs; contextual reading around each source passage; cross-checking of network-engineering and current empirical claims against primary technical or institutional sources. Printed page numbers, not PDF page indices, are used below.

The working file was being edited during the audit. The hash above is the frozen reference for all line numbers and judgments in this report; changes made after that snapshot require a short drift check rather than a new source audit.

## Executive verdict

Most of the direct quotations are transcribed accurately, and the Stiegler, Simondon, Derrida, Hui, and historical-network sources are generally well chosen. The draft's citation problem is not mainly fabricated evidence. It is a recurrent gap between what a source literally supports and the stronger claim built around it.

The most consequential problems are:

1. **Hui is quoted accurately but represented backwards at line 188.** His statement that a digital object appears to lack internal reciprocal causality is an opening objection that he immediately answers, not a concession of his final position.
2. **The contrast with postphenomenology at line 39 contradicts Verbeek.** Verbeek expressly denies fixed human/object poles and treats both as constituted through mediation. The short-chain limitation is real; the alleged pregiven triad is not.
3. **The network architecture section repeatedly moves from true quotations to false or overbroad technical conclusions.** An IP address identifies an interface, not stored content; the end-to-end argument does not say the network performs no operations on data; NATs, firewalls, proxies, caches, and other middleboxes invalidate “nothing in transit”; Internet routing is not aptly described as trust-based; and Tanenbaum's local claims do not establish that no router has a topology map.
4. **The paper's opening use of Derridean iterability conflates repeatability with physical token persistence.** Derrida supports citability and functioning across altered contexts, not the proposition that “bare matter” remains unchanged. Since the paper's aporia depends on this distinction, this is structurally important.
5. **Several small textual errors are clear and easy to repair:** Gasché is misquoted; the Stiegler quotation at line 94 is silently rewritten; six page locators are wrong; a qualifier is omitted from Stiegler at line 106; and Beardsworth's grammatical subject is changed.
6. **The conclusion's contrast between broadcast simultaneity and “the internet” is too categorical.** The internet supports livestreams, synchronized mass streams, and rebroadcast as well as asynchronous and personalized composition. The Stiegler quotation is accurate; the universal contrast is not.

The draft is therefore citable after revision, but the Hui, Verbeek, Derrida/type-token, and network-architecture problems should be treated as argument-level corrections rather than copyedits.

### Status key

- **PASS** — accurate and contextually apt.
- **QUALIFY** — source and/or wording is accurate, but the surrounding inference needs narrowing or explicit ownership by the author.
- **FIX** — inaccurate quotation, locator, attribution, or contextual representation.
- **ADD SOURCE / FRAME** — illustrative or empirical language that presently lacks the evidence or fictional framing it needs.

## Priority findings and repairs

### 1. Hui's “at first glance” objection is presented as his conclusion — FIX

At line 188, the wording “no reciprocal causal mechanism inside the digital object that allows for its self-stabilization” is verbatim from Hui, p. 56. The contextual description is not. Hui introduces it with **“At first glance”** and then immediately offers his alternative: databases, algorithms, and network protocols become associated milieux, reciprocal causality is controllable, and digital objects can develop an associated milieu of their own (pp. 56–57). The footnote at line 194 partly discloses this answer, but the main text still says that Hui “concedes the decisive point.” That makes a provisional objection look like a final concession.

A fair disagreement would read approximately:

> Hui acknowledges an initial difficulty in transferring Simondon's criterion to digital objects: reciprocal causality is not found *inside* the digital object. He answers it by relocating the associated milieu to the databases, algorithms, protocols, users, and data structures through which the object is stabilized. My disagreement concerns that relocation: it does not yet show the same energetic, self-conditioning causal loop by which Simondon individuates the technical machine.

This preserves the paper's possible objection without misdescribing Hui. Also revise the footnote's list: Hui's milieu includes users and data structures as well as schemas, databases, algorithms, and protocols.

### 2. The Verbeek contrast is textually reversed — FIX

Line 39 says postphenomenology “presuppos[es] the subject–object–technology triad rather than accounting for the genesis of that relation.” Verbeek says the opposite around pp. 129–131: mediation is not something inserted between fixed poles; humans and world are constituted in technologically mediated relations. The wording therefore attributes to Verbeek the position he explicitly rejects.

The second half of the footnote is defensible. Around pp. 163–166 Verbeek deliberately focuses on short human–technology chains rather than wider networks. The clean distinction is consequently **scope and analytical scale**, not a fixed triad:

> Postphenomenology likewise treats humans and world as constituted through technological mediation. The present analysis differs in scale and site: Verbeek deliberately concentrates on short human–artifact chains, whereas this paper asks about distributed operations occurring across a wider technical network and, at the site of machinic recomposition, without a presently perceiving subject.

### 3. Iterability is not the persistence of one untouched token — FIX / REBUILD

Derrida's pp. 7 and 12 support repeatability, citability, and the capacity to function after separation from a determinate sender, addressee, or context. They do not support the progression at line 21 from iterability to “bare matter subsists ... inert and altering nothing of itself,” nor the implication that a sign remains iterable because its one physical token stays exactly as left.

This matters because the paper later argues that the internet splits two claims allegedly united by writing: the mark does nothing to itself and nothing else alters it. Derrida does not make the second claim a condition of iterability. Manuscripts can fade, be recopied, mutilated, translated, or recontextualized and remain iterable. Iterability divides identity; it is not guaranteed by immutable substrate.

Separate three notions throughout:

- **material durability:** a token can persist long enough to be encountered again;
- **repeatability/iterability:** a mark can be identified and made to function across altered contexts and tokens;
- **systemic recomposability:** a technical organization can operate on marks between human encounters.

The third may still ground the paper's “second degree,” but it cannot be derived from an opposition between an untouched paper token and a mutable cybernetic token.

### 4. IP addressability is being transferred from interfaces to content — FIX

Tanenbaum's quotation at line 73 is exact: an IP address refers to a network interface, not a host. The next sentences undo that precision by saying a hard-drive mark's “location is its address” and that the mark can be fetched by address. IP itself supplies neither a content identifier nor a file location. Fetching content normally requires an application-layer name and protocol—such as a URL/URI, hostname plus path, object key, database identifier, or content hash—along with permissions and often name resolution.

The official allocation hierarchy is also not generally “international → national → institutional.” IANA allocates to five Regional Internet Registries; resources then pass through arrangements involving RIRs, Local or National Internet Registries, ISPs/operators, and users. See [IANA's number-resource overview](https://www.iana.org/numbers).

Recommended repair: keep the true claim that IP creates globally routable interface addressing, then introduce a separate application-layer account of how inscriptions become identifiable and retrievable. If addressability is philosophically decisive, this separation will strengthen rather than weaken the argument.

### 5. The end-to-end argument does not imply “nothing in transit” — FIX

Saltzer, Reed, and Clark argue that some application-specific functions can be implemented completely and correctly only with endpoint knowledge; lower-level implementations may still supply useful performance enhancements. Cerf and Kahn likewise assign gateways a deliberately limited role, but gateways read headers, route, fragment, and reformat as necessary. Neither source says that the network “is designed not to operate on what it carries,” that all content operations occur “at the endpoints, and only there,” or that the loop contains “nothing in transit.”

Modern Internet paths also contain NATs, firewalls, proxies, load balancers, caches, transcoders, and other middleboxes. The IETF's [RFC 3234](https://www.rfc-editor.org/info/rfc3234/) expressly documents how they spread processing through the network and challenge the classical end-to-end model.

A source-faithful formulation would be:

> The classical end-to-end principle places responsibility for the complete correctness of certain application functions at endpoints, while allowing lower layers and intermediaries to perform routing and limited or auxiliary functions. The contemporary Internet complicates this model through middleboxes, but it still avoids assigning semantic interpretation of arbitrary payloads to IP routing as such.

The concluding claim that “every mark lies open to rewriting from elsewhere” is also too broad. Encryption, signatures, access controls, immutable stores, and interfaces can prevent rewriting. The later qualification at line 225 is the accurate version and should govern the earlier claim.

### 6. Routing and decentralization are overdescribed — FIX / QUALIFY

Tanenbaum p. 460 describes the classical end-to-end connectivity model (“any host can send to any other”) in a discussion of how NAT breaks it; it is not an empirical guarantee that any present node can reach any other. Firewalls, private address space, access controls, filtering, and intermittent connectivity matter.

Page 480 concerns hierarchical OSPF: hierarchy means no router need know the full topology of the entire autonomous system. It does not establish the universal claim that “no node holds a master-map.” Routers may hold complete topology for an OSPF area, and core/BGP routers can maintain enormous global route tables. Page 479 supports independently operated autonomous systems, not the description “trust-based.” Interdomain routing is more accurately **policy-based cooperative routing**, and failures or malicious announcements are well documented.

Further corrections:

- an intermediary can inspect headers, but cannot simply “read the raw content” of an encrypted payload;
- a router cannot reroute a packet “of its own accord” without protocol, configuration, and policy constraints;
- a routing table is normally learned from topology and route advertisements under policy, not “past traffic become infrastructure” (line 203);
- “routing tables adjust to traffic” is true only for particular traffic-engineering or adaptive-routing systems, not a generic fact of Internet routing.

Use caches, recommender models, request logs, congestion-control state, or adaptive traffic engineering as recursive examples; do not make an ordinary routing table the sediment of past packet traffic.

### 7. The six clear locator errors — FIX

1. Line 143: “Every epoch is characterized ...” is on **TT1 p. 236**, not p. 237. The omitted middle clause also matters: the technical conditions “constitute [the epoch] as an epoch, as both suspension and continuation.”
2. Line 175: the exact phrase **“organized inorganic matter”** occurs on **TT1 p. 70**, not p. 68. Page 68 supports the element/individual/ensemble levels used at line 179.
3. Line 177: “This phenomenon of self-conditioning defines the principle ...” begins on **Simondon p. 58**, not p. 59. Page 59 develops individualization through recurrent causality, so `pp. 58–59` is the safest locator for the whole explanation.
4. Line 194: “the task that befalls philosophical thought” is on **Simondon p. 228**, not p. 229. The ensuing warning that “network” is too imprecise continues across pp. 228–229, so cite `pp. 228–229` if retaining both points.
5. Line 201: “without animating them” is on **Limited Inc p. 11**, not p. 10. Page 10 supplies the immediately preceding argument about iterability and absence, so use `pp. 10–11` if retaining the broader interpretive claim.
6. Line 229: “the constitution of electronic files and reading machines” and its continuation are on **Of Grammatology p. 91**, not p. 90, in the cited fortieth-anniversary edition.

### 8. Three quotations need textual repair — FIX

**Gasché, line 139.** The draft has “in no region of beings whatsoever.” The source reads:

> “Being present in neither a sensible nor an intelligible manner, and thus **belonging to no region whatsoever**, the infrastructure belongs ...”

The grammatical subject is **the infrastructure**, not specifically “the trace.” Either quote Gasché exactly and explain the bridge, or paraphrase without quotation marks.

**Stiegler, line 94.** The source reads, in relevant part:

> “If my living memory could not conjoin with a dead, grammatical, repeated, and automatized memory—if it could not and did not need to be reactivated by dead memory, what intentional confidence could I have in it?”

`[living memory]` does not merely clarify a pronoun; it replaces a longer clause and silently removes “could not and.” Quote the full sentence or use an explicit ellipsis and grammatical recasting.

**Stiegler, line 106.** The source says that “all summation of epigenetic events is lost **for specific memory** with the loss of the individual ...” The draft's ellipsis deletes “for specific memory,” making the claim more universal. Retain the qualifier.

### 9. Simondon's self-conditioning sentence is spliced into a different claim — FIX

Line 177 writes that self-conditioning “defines the principle” **of the technical individual**. Simondon's sentence on p. 58 actually continues: “according to which the development of technical objects is made possible without a tendency toward hypertely and then maladaptation.” The technical-individual criterion is supplied later by recurrent causality and the associated milieu, especially pp. 59 and 63.

Do not turn the quoted fragment into a genitive that is absent from the source. Either quote the full p. 58 sentence as a claim about development, or paraphrase the individualization claim and cite pp. 59, 63.

Line 194 also moves too quickly from “no associated milieu” to “an element.” Simondon calls **infra-individual** objects without associated milieux technical elements, but ensembles likewise lack a unique associated milieu. Absence of a milieu establishes “not an individual”; it does not by itself establish “element.” The paper needs a separate argument that the digital mark is infra-individual rather than an ensemble or a different kind of unit.

### 10. Beardsworth's subject is changed — FIX

At line 158, the phrase “nothing but its differentiations” is exact, but Beardsworth's grammatical subject on p. 79 is **“the quasi-concept” of arche-writing**, developed in relation to Stiegler. It is not a direct assertion that différance simpliciter is nothing but its differentiations. The claim may be defensible, but it needs an explicit bridge rather than a quotation with a substituted subject.

### 11. Husserl's terminology needs correction — FIX

Hua X §§11–16 supports the distinction between retention/primary memory and recollection or secondary memory. Brough's text does not name yesterday's recalled melody “secondary retention” in these sections. That expression belongs to Stiegler's later vocabulary. Write:

> Husserl distinguishes primary memory or retention—the just-past held in present perception—from secondary memory or recollection, in which the past is re-presented.

Then introduce Stiegler's renaming if “secondary retention” is needed later.

### 12. The epoché is the paper's transposition, not Stiegler's stated method — QUALIFY

TT2 pp. 60 and 72ff genuinely discuss the double epokhal redoubling: a technical suspension of inherited programs and a “who” that appropriates and reworks the opened possibilities. The draft's claim that its own §1.2 and §1.1 *perform* these movements is an original methodological appropriation. Stiegler does not there prescribe the analyst's deliberate bracketing of an Internet configuration.

Signal ownership: “I transpose Stiegler's double epokhal redoubling into a methodological rule ...” The example that TCP/IP “superseded circuit-switched telecommunication” also needs narrowing: packet networking reorganized and interconnected networks, but the Internet has always run over telecommunications infrastructure and has not abolished all circuit switching.

### 13. The Internet/broadcast temporal contrast is too universal — FIX

TT2 p. 241 accurately describes audiovisual industries that mass-produce temporal objects received simultaneously by millions and names this “massive temporal co-incidence.” What does not follow is that “the internet's composition yields no such co-incidence in the first place” (line 246). Livestreams, mass video premieres, synchronized online events, and simultaneous streaming reproduce precisely such coincidence, while feeds, caches, and personalized services also enable asynchronous and differently composed temporalities.

Restrict the thesis to the cases actually analysed:

> Personalized and asynchronously composed network fields need not yield the massive temporal co-incidence characteristic of broadcast; they can instead produce differently dated, individually scheduled fields.

This also brings the conclusion into line with line 237, which correctly leaves open whether Stiegler's broadcast diagnosis transfers.

### 14. The dynamic-page case is treated as the whole web — ADD SOURCE / QUALIFY

Line 223 now usefully specifies a **dynamic** web page, but it still treats request-time assembly, server-side assembly, nowhere-deposited output, and necessary non-repetition as universal properties of that class; line 244 then generalizes the example back into what “reading online ... has always been.” Dynamic output may be assembled on the server, in the browser, or across both; it may be cached or stored; its rules are deposited in HTML, scripts, templates, stylesheets, configuration, and services; and multiple users or requests can receive byte-identical responses. “Same bytes under the same address” is also not guaranteed by HTTP or IP.

Introduce the passage as a case:

> Consider a dynamically generated, personalized page: its response may be assembled at request time from stored and computed resources ...

Then specify which layers are stable, generated, cached, or personalized. The philosophical contrast becomes more credible when attached to a concrete architecture rather than “the web page” as such.

### 15. The runner example needs either a source or explicit fictionality — ADD SOURCE / FRAME

“Training readiness” is an actual product term. Garmin documents a continuously updated score based on sleep score, recovery time, HRV status, acute load, sleep history, and stress history; see the [official Garmin manual](https://www8.garmin.com/manuals/webhelp/GUID-0221611A-992D-495E-8DED-1DD448F7A066/EN-US/GUID-C21BE0C8-A08E-4DA1-B6C6-2E0E2DDDB372.html). The available product documentation does **not** establish that the score is produced from “population-level models” or that the returned score itself becomes training data in the next cycle. Cite technical documentation for those details or mark them as a constructed possibility.

Likewise, the café dialogue at line 17 is written as something actually overheard. If it is invented, begin “Imagine overhearing ...” or call it a composite vignette. Fictional examples do not require a source, but they should not present themselves as reported events.

### 16. Historical and OSI framing needs narrower language — QUALIFY

John p. 346 supports the 1915 New York–San Francisco connection; Tanenbaum pp. 151–152 supports the postal analogy; Abbate pp. 140–141 supports ARPANET's 1983 TCP/IP cutover. The larger paragraph nonetheless compresses history too hard:

- packet switching was developed on both sides of the Atlantic (not only in American defence-industry laboratories);
- circuit-switched telephony established an end-to-end circuit through switches, not simply a permanent “direct point-to-point connection” in the ordinary sense;
- ARPANET's cutover was a major consolidation milestone, not the instant conversion of all networks into one standard.

Russell's quotation at line 71 is exact, and Clark's “rough consensus and running code” is authentic. Russell's point, however, is that Internet standards acquired authority through **broad consensus and widespread implementation**. The draft then collapses the pair into implementation alone: “The only governing syntax is an implemented syntax.” That overstates the cited source. “The OSI model survives only as a pedagogical heuristic” is also too absolute and not established by pp. 48, 52. State that OSI lost the standards contest to TCP/IP and remains influential as a conceptual/reference model.

## Complete citation-occurrence ledger

Every citation cluster in the audited snapshot appears below. Multiple clusters on one line are kept together, but each locator and key is separately addressed.

| Line | Citation cluster(s) | Accuracy and contextual fit | Status / action |
|---:|---|---|---|
| 21 | `@derridalimited`, pp. 7, 12 | Pages support repeatability/citability across contexts. They do not ground immutable matter or identify iterability with the persistence of one token. | **FIX** the inference; retain citation for iterability. |
| 29 | `@tt1; @tt2; @tt3` | The trilogy is a reasonable umbrella citation for technics as externalized memory and co-constitutive exteriorization. The most exact local warrant for “exteriorization without a preceding interior” is TT1 p. 141. | **PASS**, but add a precise locator if this sentence must carry close textual weight. |
| 37 | `@google2019books`; `@wuSearchingOnlineBook2013`, p. 81 | Google's 2023 page says more than 40 million books; Wu accurately reports Google's 2010 estimate of roughly 130 million unique titles. These are different dates and measures, so use them as scale indicators, not a coverage ratio. | **QUALIFY** and repair Google metadata. |
| 39 | `@ihde1990technology; @verbeek2005what`; Verbeek pp. 130–131, 165–166 | Mediation and short-chain focus are supported. The claim that Verbeek presupposes fixed subject/object/technology poles is contradicted by pp. 129–131. | **FIX** the positioning; retain the scale contrast. |
| 63 | John p. 346; Tanenbaum pp. 151–152; Abbate pp. 140–141 | The cited facts and postal quotation are accurate. The surrounding account overstates US-only origins, point-to-point predecessors, and the scope of the 1983 consolidation. | **QUALIFY** historical synthesis. |
| 71 | Russell pp. 48, 52; Russell p. 51; Clark plus Russell pp. 55–56 | Quotations are accurate. OSI's government/de jure status and TCP/IP's consensus-plus-implementation are supported. “Fully specified,” “only pedagogical,” and implementation as the *only* norm go beyond the sources. | **QUALIFY**; preserve consensus as well as implementation. |
| 73 | Tanenbaum pp. 448–449 | Quotation about interfaces is exact. It directly conflicts with the ensuing equation of IP address and stored mark. Allocation hierarchy also needs an institutional source. | **FIX** application/IP layer conflation. |
| 75 | Tanenbaum pp. 460, 480; p. 479 | The pages contain the invoked concepts, but p. 460 describes an architectural model that NAT disrupts; p. 480 is about OSPF hierarchy; p. 479 supports independently operated networks. They do not jointly establish trust-based routing, universal reachability, or no topology-holding router. | **FIX / QUALIFY**. |
| 81 | Saltzer et al.; Cerf and Kahn, named sections | Bibliographic identity and section titles are correct. The end-to-end principle is overread as “only endpoints act” and “nothing in transit.” | **FIX** the paraphrase; add an RFC/middlebox source for present architecture. |
| 88 | TT1 p. 178 | Exact quotation and apt use for co-constitution of who/what. | **PASS**. |
| 94 | Husserl §§11–16; TT2 p. 222 | Husserl locator is right for primary memory/retention versus secondary memory/recollection, but not the wording “secondary retention.” The TT2 sentence is materially rewritten inside brackets. | **FIX** both terminology and quotation. |
| 96 | Derrida p. 7; TT2 p. 42 | Both quotations are exact and contextually apt for writing beyond an addressee and tertiary memory's conditioning of living retentions. The final melody claim remains an interpretive step rather than a direct entailment. | **PASS / QUALIFY** the last inference. |
| 102 | TT1 p. 137; pp. 139–140; p. 139 | Wording and locators are correct. “Phusis ...” and “opens appearing ...” are Derrida quoted within Stiegler. | **PASS**, but say “Stiegler, quoting Derrida” or cite Derrida directly. |
| 104 | TT1 p. 175; p. 140 | Both quotations are exact and appropriately used for the genetic/nongenetic passage and epiphylogenesis. | **PASS**. |
| 106 | TT1 p. 141; p. 177 twice | “Exteriorization ...” and “new state of matter” are exact. The longer p. 177 quotation omits the limiting phrase “for specific memory.” | **FIX** the omitted qualifier; otherwise **PASS**. |
| 108 | TT1 p. 140 | Supports conservation/accumulation/sedimentation of successive epigeneses. The iterative characterization is a reasonable interpretation. | **PASS**. |
| 110 | TT1 p. 243 | “A transcendental concept” is exact. The surrounding empirico-transcendental problem is consonant with the passage, provided it remains an interpretation rather than a settled Stieglerian formula. | **PASS / QUALIFY**. |
| 112 | TT2 p. 2 | Exact definition of the transductive, accurately applied to co-constituents. | **PASS**. |
| 131 | Derrida p. 12 | Exact quotation and well contextualized as citability that breaks with a given context. | **PASS**. |
| 133 | Nanjing Lectures p. 217; TT2 p. 42 | Both quotations are exact and directly support the stated identity/conditioning claims. | **PASS**. |
| 135 | Aristotle, *Physics* II.1, 192b | Supports the internal natural principle of motion/rest versus artifact qua artifact. It does not say dead matter never grows or decays; bone and wood plainly decay. | **QUALIFY** as relative functional inertia/durability. |
| 139 | *Echographies* p. 108; Gasché p. 149 | Derrida quotation is exact and apt for the objection. Gasché is misquoted and its subject changed from “infrastructure” to “trace.” | Derrida **PASS**; Gasché **FIX**. |
| 143 | TT1 p. 237 | Retained wording is textually accurate, but the passage is on p. 236 and the ellipsis suppresses the constitution of an epoch as suspension and continuation. The analyst's instituted epoché is the paper's development. | **FIX** locator; **QUALIFY** method. |
| 145 | TT2 p. 60 | “Double epokhal redoubling” and its two-sided movement are supported. The TCP/IP/circuit-switch example and conversion into an analytical bracketing procedure are the author's applications. | **QUALIFY** explicitly as a transposition. |
| 147 | TT2 p. 239 | Exact wording and apt use for the relation of sedimentability and reactivatability. | **PASS**. |
| 156 | TT2 pp. 72ff | The section supports selection as double epokhal redoubling, not the claim that §1.2 and §1.1 simply *are* its two moments. | **QUALIFY** as retrospective methodological appropriation. |
| 158 | Beardsworth p. 79 | Phrase is exact; source subject is the quasi-concept of arche-writing, not différance simpliciter. | **FIX** attribution/bridge. |
| 168 | Simondon p. 26; TT1 p. 80 | Both quotations and locators are exact. They are well used to open the problem of genesis and scale. | **PASS**. |
| 170 | TT1 p. 80 | Quotation about incorporation of the human milieu is exact. It does not mean physical functions have ceased to matter; it marks an extension of concretion. | **QUALIFY** “left that behind.” |
| 175 | Simondon p. 26; TT1 p. 68 | Simondon quotation is exact. “Organized inorganic matter” is exact but located at TT1 p. 70, not p. 68. | Simondon **PASS**; TT1 **FIX locator**. |
| 177 | Simondon p. 59 | The quoted fragment starts on p. 58, and its completion concerns development without hypertely/maladaptation, not “the principle of the technical individual.” Pages 59 and 63 support the latter in different wording. | **FIX** wording and locator. |
| 179 | Simondon p. 63; TT1 p. 68; Simondon pp. 66–67; TT1 pp. 82–83 | All quotations/locators are accurate and the individual/ensemble contrast is well grounded. Claims that each member necessarily closes its own loop and remains external are interpretive generalizations. | **PASS / QUALIFY** the generalization. |
| 181 | TT1 p. 80 | Quotation is exact, but Stiegler raises a scale problem; he does not prove the draft's single higher-order milieu. Telecommunication does not annul distance/delay, and ordinary routing tables do not necessarily adjust to traffic. | **QUALIFY** as the paper's thesis and correct the technical premises. |
| 183 | *Automatic Society* p. 39 | Stiegler explicitly names IP as the technical milieu through which the network of networks forms. | **PASS**. |
| 185 | *Symbolic Misery* p. 66 | Stiegler's naming of the networked technical system as a technical individual is accurately reported; the paper clearly marks its disagreement. | **PASS**. |
| 188 | Hui generally; Hui p. 56 | Exact quotation, but the cited sentence is a provisional objection Hui immediately answers. “Concedes” misrepresents the argument. | **FIX** contextual account. |
| 194 | Hui pp. 53, 57; Simondon p. 63; Simondon p. 66; Simondon p. 229 | Hui's network-as-milieu assignment and Simondon's sine-qua-non criterion are supported. P. 66 does not make every nonindividual an element. The quoted “task” phrase is actually on p. 228; the discussion warning that “network” is too imprecise continues across pp. 228–229. | **QUALIFY / FIX** element inference and locator; use pp. 228–229's warning constructively. |
| 201 | Derrida p. 10 | Exact wording, but the quotation is on p. 11. It supports functioning without active semantic animation, not necessarily an operation wholly without human operators. Derrida's pp. 7–11 together provide the stronger absence case. | **FIX locator / QUALIFY** “iteration never required a reader,” or cite the broader passage. |
| 203 | *Symbolic Misery* pp. 8, 70 | Pages support mnemotechnologies and their industrial/technical transformation. They do not support the routing-table example or the claim that all operative infrastructure is sedimented content. | Citation **PASS**; surrounding technical example **FIX**. |
| 221 | TT1 pp. 82–83; p. 77 | Questions about the third milieu and the “fades” quotation are exact. Identifying the paper's computed milieu with Stiegler's third milieu is a defended extension, not a source-level fact. | **PASS / QUALIFY** ownership. |
| 227 | Hui 2019 p. 211 | Exact conceptual locus for tertiary protention and preemption; apt use for algorithmically anticipated options. | **PASS**. |
| 229 | *Of Grammatology* p. 90 | Both quoted fragments are exact and belong to the same passage, but the cited fortieth-anniversary edition prints it on p. 91. The continuation—not absolute rupture—claim is especially well supported. | **FIX locator**; otherwise **PASS**. |
| 237 | *Symbolic Misery* pp. 70–71; p. 66 | Formalization of the reader and personalization/capture are accurately reported. The footnote responsibly treats second-degree iterability as the paper's reframing. | **PASS**. |
| 246 | TT2 p. 241 | Both “mass-produce ... simultaneously” and “massive temporal co-incidence” are exact and contextual. The claim that Internet composition yields no coincidence is false without restriction to asynchronous/personalized cases. | Citation **PASS**; contrast **FIX**. |

## Complete quotation ledger

### A. Source-attributed quotations

This table audits the quoted wording itself. Contextual problems already explained above are cross-referenced rather than repeated.

| Line | Quoted wording (abbreviated) | Textual result |
|---:|---|---|
| 63 | “analogous to sending a series of letters ...” | **Exact**, Tanenbaum pp. 151–152. |
| 71 | “status as standards depended on broad consensus and widespread implementation” | **Exact**, Russell p. 51. Do not reduce the pair to implementation alone. |
| 71 | “rough consensus and running code” | **Exact/authentic**, Clark's 1992 IETF plenary; also accurately contextualized by Russell. |
| 73 | “an IP address does not actually refer to a host ... network interface” | **Exact**, Tanenbaum pp. 448–449. Surrounding content-location inference is incompatible with it. |
| 88 | “The who and the what ... twin faces ...” | **Exact**, TT1 p. 178. |
| 94 | “If [living memory] did not need ...” | **Not a faithful bracketed edit**: it removes the conjoining clause and “could not and.” Quote fully or paraphrase. |
| 96 | “a writing that is not structurally readable ... beyond the death ...” | **Exact**, *Limited Inc* p. 7. |
| 96 | “Tertiary memory always already inhabits ...” | **Exact**, TT2 p. 42. |
| 102 | “the pursuit of life by means other than life” | **Exact**, TT1 p. 137. |
| 102 | “Phusis as life was already différance” | **Exact**, TT1 p. 139; Stiegler is quoting Derrida. |
| 102 | “opens appearing and the signification” | **Exact**, TT1 p. 139; same secondary-attribution caveat. |
| 104 | “the passage from a genetic différance to a nongenetic différance” | **Exact**, TT1 p. 175. |
| 104 | “the conservation, accumulation, and sedimentation of successive epigeneses” | **Exact**, TT1 p. 140. |
| 106 | “an exteriorization without a preceding interior” | **Exact**, TT1 p. 141. |
| 106 | “all summation of epigenetic events is lost [...]” | **Incompletely quoted**: restores “for specific memory” before “with the loss.” |
| 106 | “a new state of matter” | **Exact**, TT1 p. 177. |
| 110 | “a transcendental concept” | **Exact**, TT1 p. 243. |
| 112 | “whose elements are constituted such that one cannot exist ...” | **Exact**, TT2 p. 2. |
| 131 | “Every sign ... can be cited ... infinity of new contexts ...” | **Exact**, *Limited Inc* p. 12. |
| 133 | “The totality of tertiary retentions constitutes ... epiphylogenesis” | **Exact**, *Nanjing Lectures* p. 217. |
| 133 | “tertiary memory always already inhabits ...” | **Exact**, TT2 p. 42 (repeat occurrence). |
| 139 | “does not belong ... to the field of what it makes possible” | **Exact**, *Echographies* p. 108. |
| 139 | “in no region of beings whatsoever” | **Misquotation**. Source: “belonging to no region whatsoever”; subject: “the infrastructure.” |
| 143 | “characterized by the technical conditions of actual access ...” | Retained words **exact**, but page is **236**, not 237; omission hides an important clause. |
| 147 | “the technical sedimentability that alone makes reactivatability possible” | **Exact**, TT2 p. 239. |
| 158 | “nothing but its differentiations” | **Exact words**, Beardsworth p. 79; changed subject makes present attribution misleading. |
| 168 | “not this or that thing given hic et nunc, but that of which there is genesis” | **Exact**, Simondon p. 26. |
| 168 | “should no longer be thought on the scale of the object ... system” | **Exact**, TT1 p. 80. |
| 170 | “it is then essentially the human milieu ... incorporated ...” | **Exact**, TT1 p. 80. |
| 175 | “so well connected ... reciprocal exchanges of energy ...” | **Exact**, Simondon p. 26. |
| 175 | “organized inorganic matter” | **Exact wording**, but TT1 p. **70**, not p. 68. |
| 177 | “this phenomenon of self-conditioning defines the principle” | **Exact fragment**, but begins p. 58 and is completed differently from the draft's syntax. |
| 179 | “technical individual whenever the associated milieu exists ... sine qua non ...” | **Exact**, Simondon p. 63. |
| 179 | “only the results ... without allowing any interaction with their conditioning” | **Exact**, Simondon pp. 66–67. |
| 179 | “could not the contemporary technical system itself be apprehended as an object ...?” | **Exact**, TT1 pp. 82–83. |
| 179 | “what is the third milieu engendered by contemporary technics?” | **Exact**, TT1 pp. 82–83. |
| 181 | “no longer be thought on the scale of the object ... system” | **Exact**, TT1 p. 80 (repeat occurrence). |
| 188 | “reciprocal causal mechanism inside the digital object ...” | **Exact**, Hui p. 56; quotation is contextually inverted by “concedes.” |
| 194 | “the task that befalls philosophical thought” | **Exact**, Simondon p. **228**, not p. 229. The ensuing discussion says generic “network” is too imprecise and continues onto p. 229. |
| 201 | “without animating them ... attention and intention of signification” | **Exact**, *Limited Inc* p. **11**, not p. 10. |
| 221 | “fades, as if ... engendered a third milieu” | **Exact**, TT1 p. 77. |
| 229 | “the constitution of electronic files and reading machines” | **Exact**, *Of Grammatology* p. **91**, not p. 90. |
| 229 | “enlarges differance and the possibility of putting in reserve” | **Exact**, same sentence and page. Note the edition's spelling “differance.” |
| 237 | “personalization” | **Exact term in the cited discussion**, *Symbolic Misery* p. 66. |
| 246 | “mass-produce temporal objects heard or seen simultaneously by millions” | **Exact**, TT2 p. 241. |
| 246 | “massive temporal co-incidence” | **Exact**, same context. |

### B. Quotation marks not used for external source quotation

| Line(s) | Quoted language | Evaluation |
|---:|---|---|
| 3–8 | YAML title, subtitle, tag, author | Metadata syntax only; no verification issue. |
| 17 | “I stalked your social media ...”; “the whole world is on there” | Presented as overheard speech. Mark as imagined/composite unless it is a documented event. The second phrase is a plausible commonplace, not evidence for the strong “central locus of human memory” thesis by itself. |
| 52 | “training readiness” | Real Garmin product label. Add a product/technical citation; unsupported details about population models and feedback should be sourced or made hypothetical. |
| 68 | “inflection” (twice) | Draftnote metalinguistic mention only. |
| 81 | “The Gateway Notion”; “Segment and Packet Formats” | Exact section titles used as citation locators, not quotations offered as evidence. |
| 121, 123, 125, 127 | Quotations from the paper inside the author's draftnote | Self-quotation for revision tracking; accurate against adjacent draft prose, not external evidence. |
| 141, 149 | “the internet” | Scare/metalinguistic quotation marking the problem of delimitation; makes sense in context. |
| 175 | “organization” | Metalinguistic return to the term introduced in §0; makes sense, though italics may be cleaner than quotation marks. |
| 201 | “reading” | Legitimate scare quotation distinguishing formal machine manipulation from human reading. |

Single quotation marks nested inside verified source quotations—such as `'epiphylogenesis'`, `'itself'`, and `'differantiation'`—match the cited texts or their typography and need no independent correction.

## Bibliography and source-record corrections

1. **`google2019books`**
   - The key year says 2019, but the item is dated 2023-01-27.
   - The stale comment still labels the entry an unverified placeholder.
   - `author = {{Marini, Ari}}` treats the whole string as a protected/literal name; use `author = {Marini, Ari}`.
   - Update the URL to `https://blog.google/products-and-platforms/products/search/google-books-library-project/`.
   - The official page says “more than 40 million books,” not necessarily 40 million independently verified digitized *unique titles*. Keep Google's wording.

2. **Google's 2010 total**
   - Wu p. 81 accurately reports the 129,864,880 estimate, so the present citation is not wrong.
   - Prefer or add Google's original 2010 post, [“You can count the number of books in the world on 25,972,976 hands”](https://googleblog.blogspot.com/2010/08/you-can-count-number-of-books-in-world.html), if the claim is retained.

3. **`stiegler2020nanjing`**
   - `translatior` → `translator`.
   - `Open Humanites Press` → `Open Humanities Press`.

4. **`derridagramm`**
   - Restore `edition = {Fortieth-Anniversary Edition}`. The corrected page-91 locator is edition-sensitive.

5. **`clark1992crystal`**
   - The quotation is genuine, but the entry has no URL or page/slide locator. Add the official [IETF 24 proceedings](https://www.ietf.org/proceedings/24.pdf) and identify the plenary presentation/slide if your style permits.

6. **Technical architecture sources**
   - Keep Saltzer et al. and Cerf/Kahn, but add an architectural source acknowledging contemporary deviations from the pure end-to-end picture, especially [RFC 3234](https://www.rfc-editor.org/info/rfc3234/).
   - Cite [IANA](https://www.iana.org/numbers) for the present address-allocation hierarchy rather than making Tanenbaum bear an institutional claim it is not cited for.

7. **`abbate1999inventing`**
   - The 1999 date in the bibliography is correct. A local PDF filename saying 2000 is not a bibliographic error.

## Claims that need new citations even though they contain no present citation marker

These are close enough to the cited passages to look sourced, but are not actually warranted by the attached citation:

- line 17: “much of what has ever been written, photographed, or recorded” and “singular ... central locus of human memory” are much broader than the Google Books note;
- lines 50–52: remote storage, “countless other runners,” population-level modelling, social notification, and output-as-new-data;
- line 63: US-only packet-switching origin and all-network consolidation in 1983;
- line 73: IANA-to-national-to-institutional allocation and IP-level fetching of content;
- line 75: trust-based routing, universal node reachability, absence of topology maps, intermediary readability, discretionary rerouting;
- line 77: telephone-network characterization and content-indifference should be supported by a networking source if made historically contrastive;
- line 81: exclusive endpoint processing, “nothing in transit,” and universal rewritability;
- lines 181, 203: routing tables as traffic sediment and generic traffic-responsive routing;
- lines 223, 244: server-only/request-time page assembly, non-deposited rules, nowhere-stored output, necessary non-repetition, and the generalization from a dynamic case to online reading as such;
- line 246: absence of Internet simultaneity.

## Recommended revision order

1. Repair Hui and Verbeek, because these are fairness-to-interlocutor problems visible to expert readers.
2. Rebuild the type/token/iterability premise before polishing later uses of “second-degree iterability.”
3. Correct the IP/addressability and end-to-end sections; the later concepts of distributed recursivity and hyper-textuality depend on them.
4. Narrow dynamic-page and asynchronous-time claims to specified cases.
5. Make the six locator corrections and three quotation repairs.
6. Correct Husserl, Beardsworth, and the Simondon element inference.
7. Add or fictionalize the runner/product example and clean the bibliography records.

## Bottom line

The strongest evidentiary spine is the Stiegler–Simondon sequence: most quotations there are exact and often unusually well chosen. The weakest spine is the move from textbook network descriptions to ontological properties of “the internet.” In that section, true statements about interfaces, layered routing, endpoints, and autonomous systems repeatedly become stronger claims about content identity, universal accessibility, trust, absence of intermediaries, and recursive traffic memory. Correcting those transitions will do more than improve factual accuracy: it will force the paper to specify which layer and which class of Internet service actually realizes the philosophical structure it names.
