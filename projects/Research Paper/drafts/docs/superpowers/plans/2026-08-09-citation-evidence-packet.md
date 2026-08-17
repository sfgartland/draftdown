# Citation Evidence Packet Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce source-page excerpts for the working draft with the relevant passages visibly highlighted and indexed back to every citation in the audit.

**Architecture:** A manifest will map each citation key and locator to a local source, one or more short search fragments, and an annotation category. A temporary PyMuPDF-based generator will locate those fragments, extract the relevant source pages with contextual neighbors where needed, apply searchable highlight annotations, and assemble both source-specific excerpts and one combined packet. A Markdown index will map draft lines to packet sections and disclose any citation for which no passage-level page can be extracted.

**Tech Stack:** BibLaTeX metadata, `pdftotext`, PyMuPDF (`fitz`), optional Tesseract OCR for image-only pages, Markdown, PDF annotations.

## Global Constraints

- Do not modify `working-draft-repaper.md` or `repaper-bibliography.bib`.
- Audit against the frozen draft hash `88eb91e9d826391fd04f83166f402ac946b080108d1ff40f5df4ecf097e2f5bd`.
- Preserve the cited edition and printed pagination in every excerpt label.
- Use yellow for passages directly quoted or accurately paraphrased in the draft, orange for surrounding context that materially qualifies the draft, and cyan for corrective technical/institutional evidence.
- Extract enough context to make the audit judgment independently inspectable.
- Keep generated artifacts under `feedback-on-drafts/citation-evidence-2026-08-09/`.

---

### Task 1: Citation evidence manifest

**Files:**
- Create: `/tmp/citation-evidence-build/manifest.json`
- Read: `working-draft-repaper.md`
- Read: `feedback-on-drafts/citation-and-quotation-audit-2026-08-09.md`
- Read: `repaper-bibliography.bib`

**Interfaces:**
- Consumes: the 72 citation clusters and source-level judgments in the audit.
- Produces: a JSON array whose records contain `key`, `locator`, `draft_lines`, `source_path`, `printed_pages`, `extract_pages`, `highlights`, `context_note`, and `status`.

- [ ] **Step 1: Parse and cross-check the inventory**

Run the existing Perl inventory command against the frozen snapshot and assert `clusters=72`, `key_uses=76`, and `distinct_keys=27`.

- [ ] **Step 2: Resolve local source files**

Read each cited BibLaTeX entry, verify every `file` path, and use `rg --files` to locate cited editions without a populated `file` field. Record sources that are web-only separately.

- [ ] **Step 3: Encode passage searches**

For every passage-level citation, record a short distinctive fragment exactly as it appears in the cited edition. For context-sensitive findings, add the adjacent counterpassage—for example Hui's “At first glance” and “Alternatively, however,” and Verbeek's mutual-constitution statement.

- [ ] **Step 4: Validate manifest coverage**

Assert that each of the 72 clusters maps either to an extract record or to an explicit `no_page_level_locator` record. Fail if any citation key or cluster is absent.

### Task 2: Highlighted source excerpts

**Files:**
- Create: `/tmp/citation-evidence-build/build_evidence.py`
- Create: `feedback-on-drafts/citation-evidence-2026-08-09/sources/*.pdf`

**Interfaces:**
- Consumes: `/tmp/citation-evidence-build/manifest.json`.
- Produces: one searchable, annotated excerpt PDF per cited source.

- [ ] **Step 1: Write validation-first generator checks**

Before saving output, make the generator reject records whose source is missing, requested source page is absent, no configured fragment is found, or a page expected to contain a highlight receives zero annotations.

- [ ] **Step 2: Locate pages and highlight rectangles**

Use PyMuPDF text search with normalized fragments. Add yellow, orange, or cyan highlight annotations according to the manifest, with the full audit note stored in the annotation metadata.

- [ ] **Step 3: Handle image-only pages**

For pages with no usable text layer, render at 300 dpi, obtain word boxes with Tesseract TSV, and translate the matched word-range coordinates back to PDF points before adding the annotation.

- [ ] **Step 4: Extract contextual pages**

Copy the cited page and any manifest-listed context page into a new PDF. Preserve the original page as a full-page image/vector page rather than reflowing text. Add a small top-margin label only when it does not obscure source content.

- [ ] **Step 5: Verify every generated source PDF**

Reopen each output, assert it has at least one page, and count highlight annotations. Compare the count to the manifest's expected minimum.

### Task 3: Web and standards evidence

**Files:**
- Create: `feedback-on-drafts/citation-evidence-2026-08-09/sources/web-and-standards-evidence.pdf`

**Interfaces:**
- Consumes: the official Google Books, IANA, RFC Editor, IETF, and Garmin URLs recorded in the audit.
- Produces: printable evidence pages with source title, URL, retrieval date, relevant excerpt, and highlighted text.

- [ ] **Step 1: Capture authoritative pages**

Retrieve the official pages already verified in the audit. Prefer publisher-supplied PDF (IETF proceedings/RFC) and print-to-PDF for HTML pages.

- [ ] **Step 2: Highlight the relevant institutional statements**

Highlight Google's “more than 40 million books,” IANA's RIR allocation chain, RFC 3234's definition and examples of middleboxes, and Garmin's enumerated training-readiness inputs.

- [ ] **Step 3: Record provenance**

Put the canonical URL and retrieval date `2026-08-09` on a non-obscuring cover strip or preceding evidence page.

### Task 4: Combined packet and index

**Files:**
- Create: `feedback-on-drafts/citation-evidence-2026-08-09/README.md`
- Create: `feedback-on-drafts/citation-evidence-2026-08-09/citation-evidence-packet-2026-08-09.pdf`

**Interfaces:**
- Consumes: all source-specific excerpt PDFs and the manifest.
- Produces: one navigable packet plus a line-level Markdown lookup index.

- [ ] **Step 1: Write the index**

List the color legend, snapshot hash, source editions, and a table mapping every citation-bearing draft line to source file, printed page, packet page, and audit verdict.

- [ ] **Step 2: Assemble the packet**

Insert a generated cover/legend followed by the source PDFs in citation-key order. Add PDF table-of-contents entries for each source and printed page.

- [ ] **Step 3: Disclose non-extractable general citations**

For trilogy-wide or otherwise unlocated citations, add an index row explaining that no passage-level page was claimed and point to the more precise occurrences from the same source where available.

### Task 5: Final verification

**Files:**
- Verify: `feedback-on-drafts/citation-evidence-2026-08-09/README.md`
- Verify: `feedback-on-drafts/citation-evidence-2026-08-09/citation-evidence-packet-2026-08-09.pdf`
- Verify: `feedback-on-drafts/citation-evidence-2026-08-09/sources/*.pdf`

**Interfaces:**
- Consumes: all generated artifacts.
- Produces: a machine-checked completion report.

- [ ] **Step 1: Verify manifest-to-index coverage**

Assert all 72 citation clusters have an index disposition and all 27 keys appear.

- [ ] **Step 2: Verify PDFs**

Open every PDF with both `pdfinfo` and PyMuPDF; assert no damaged files, no zero-page files, and the expected annotation count.

- [ ] **Step 3: Spot-check visual placement**

Render at least Hui pp. 56–57, Verbeek pp. 129–131, Gasché p. 149, TT2 p. 222, TT1 pp. 70 and 236, Simondon pp. 58–59, and the RFC middlebox page; inspect the rendered images to ensure highlights cover the intended passages without obscuring text.

- [ ] **Step 4: Run repository checks**

Run `git diff --check -- feedback-on-drafts/citation-evidence-2026-08-09 docs/superpowers/plans/2026-08-09-citation-evidence-packet.md` and report the exact output.
