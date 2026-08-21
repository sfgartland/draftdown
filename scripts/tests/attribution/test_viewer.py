"""`attr view` — self-contained HTML report. Pure presentation of engine output.

Fixtures build `AnalysisResult` directly (no git, no ledger, no engine), so
these tests stay fast and independent, per the task-7 ruling that the brief's
`sample_result`/`sample_result_with_html`/`THRESHOLDS` gap is filled here.
"""

import json
import re

import pytest

from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AncestorRef,
    AttributedToken,
    CommitInfo,
    DescentSignals,
    OriginRef,
    SentenceLineage,
    TaintRoot,
    Token,
    Unit,
)
from attribution.viewer import render, render_index, write

HOOKED_AGENTS = ("claude", "codex")
THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}

_EXTERNAL = re.compile(r"""(?:src|href)\s*=\s*["'](?!#)(?:https?:)?//""", re.I)

PATH = "drafts/a.md"


def _tok(index, text, start, end, agent, commit, line):
    return AttributedToken(
        Token(text, text.casefold(), start, end, line, "body", True),
        OriginRef(agent, commit, PATH, index),
    )


@pytest.fixture
def sample_result() -> AnalysisResult:
    """One file, four sentences in two paragraphs, exercising every axis:

    - sentence 0: pure `claude` tokens, NO lineage record at all (ruling #1:
      the token layer alone must still highlight it `origin-claude`).
    - sentence 1: pure `unknown` (pre-baseline) tokens, no lineage record.
    - sentence 2: pure `human` tokens, WITH a lineage record whose root
      still holds identity under `THRESHOLDS` (`descended=True`) — plus one
      superseded ancestor, to exercise the ancestry chain and the ruling #2
      normalized-text labelling (the root/ancestor text is a different,
      lowercased phrase from the real-case current sentence).
    - sentence 3: one `claude` token mixed with `human` tokens (`origin-mixed`).
    """
    tokens = (
        # Sentence 0: "Claude wrote this sentence." (adjacent final period).
        _tok(0, "Claude", 0, 6, "claude", "c-claude", 1),
        _tok(1, "wrote", 7, 12, "claude", "c-claude", 1),
        _tok(2, "this", 13, 17, "claude", "c-claude", 1),
        _tok(3, "sentence", 18, 26, "claude", "c-claude", 1),
        _tok(4, ".", 26, 27, "claude", "c-claude", 1),
        # Sentence 1: "Ancient prose remains." — offsets reset per sentence;
        # `_sentence_text` resets its own gap tracking per call, so reusing
        # small local ranges across sentences is safe and realistic.
        _tok(5, "Ancient", 0, 7, "unknown", "base", 2),
        _tok(6, "prose", 8, 13, "unknown", "base", 2),
        _tok(7, "remains", 14, 21, "unknown", "base", 2),
        _tok(8, ".", 21, 22, "unknown", "base", 2),
        # Sentence 2: "Human revised the phrasing carefully."
        _tok(9, "Human", 0, 5, "human", "c-human2", 3),
        _tok(10, "revised", 6, 13, "human", "c-human2", 3),
        _tok(11, "the", 14, 17, "human", "c-human2", 3),
        _tok(12, "phrasing", 18, 26, "human", "c-human2", 3),
        _tok(13, "carefully", 27, 36, "human", "c-human2", 3),
        _tok(14, ".", 36, 37, "human", "c-human2", 3),
        # Sentence 3: "Claude and human shared this." (mixed origins).
        _tok(15, "Claude", 0, 6, "claude", "c-claude2", 4),
        _tok(16, "and", 7, 10, "human", "c-human3", 4),
        _tok(17, "human", 11, 16, "human", "c-human3", 4),
        _tok(18, "shared", 17, 23, "human", "c-human3", 4),
        _tok(19, "this", 24, 28, "human", "c-human3", 4),
        _tok(20, ".", 28, 29, "human", "c-human3", 4),
    )
    sentences = (
        Unit("sentence", 0, 5, "s0"),
        Unit("sentence", 5, 9, "s1"),
        Unit("sentence", 9, 15, "s2"),
        Unit("sentence", 15, 21, "s3"),
    )
    paragraphs = (
        Unit("paragraph", 0, 9, "pA"),
        Unit("paragraph", 9, 21, "pB"),
    )
    file = AnalyzedFile(PATH, "c-human3", tokens, sentences, paragraphs, "hash")
    lineage_s2 = SentenceLineage(
        PATH,
        2,
        (
            TaintRoot(
                "c-claude-root",
                "claude",
                PATH,
                2,
                ("claude", "originally", "wrote", "something", "different"),
            ),
        ),
        # (0.10, 0.30, 0.90): edit(0.30)<=0.50 and vocab(0.90)<=0.50 is False,
        # so this root's frontier is not broken -- still descended, best=0.90.
        ((DescentSignals(0.10, 0.30, 0.90),),),
        (AncestorRef("c-claude-superseded", "claude", PATH, ("earlier", "claude", "draft")),),
    )
    commits = (
        CommitInfo("base", "2026-01-01T00:00:00Z", "unknown", "baseline"),
        CommitInfo("c-claude", "2026-01-02T00:00:00Z", "claude", "hook"),
        CommitInfo("c-claude-superseded", "2026-01-03T00:00:00Z", "claude", "hook"),
        CommitInfo("c-claude-root", "2026-01-04T00:00:00Z", "claude", "hook"),
        CommitInfo("c-human2", "2026-01-05T00:00:00Z", "human", "watcher"),
        CommitInfo("c-claude2", "2026-01-06T00:00:00Z", "claude", "hook"),
        CommitInfo("c-human3", "2026-01-07T00:00:00Z", "human", "watcher"),
    )
    return AnalysisResult("c-human3", (file,), commits, (), (lineage_s2,))


@pytest.fixture
def sample_result_with_html() -> AnalysisResult:
    """A sentence whose lone token's text is itself HTML/script-like markup."""
    token = AttributedToken(
        Token(
            "<script>alert(1)</script>",
            "<script>alert(1)</script>",
            0,
            26,
            1,
            "body",
            True,
        ),
        OriginRef("claude", "c1", PATH, 0),
    )
    sentences = (Unit("sentence", 0, 1, "s0"),)
    file = AnalyzedFile(
        PATH, "c1", (token,), sentences, (Unit("paragraph", 0, 1, "p"),), "hash"
    )
    commits = (CommitInfo("c1", "2026-01-01T00:00:00Z", "claude", "hook"),)
    return AnalysisResult("c1", (file,), commits, (), ())


@pytest.fixture
def sample_result_with_partial_hull() -> AnalysisResult:
    """One sentence, five tokens, whose surviving descendants (1 and 3) leave
    a hull narrower than the sentence itself -- mirrors
    `test_reports.test_work_items_carry_the_hull_span`'s fixture shape, so
    the hull the viewer highlights is the same hull `reports.py` already
    verifies for `WorkItem`.  Token 0 ("The") and token 4 ("here") sit
    outside the hull and must render unwrapped."""
    tokens = (
        _tok(0, "The", 0, 3, "human", "h1", 1),
        _tok(1, "rewritten", 10, 19, "human", "h1", 1),
        _tok(2, "sentence", 20, 28, "human", "h1", 1),
        _tok(3, "continues", 30, 39, "human", "h1", 1),
        _tok(4, "here", 40, 44, "human", "h1", 1),
    )
    sentences = (Unit("sentence", 0, 5, "s0"),)
    paragraphs = (Unit("paragraph", 0, 5, "p"),)
    file = AnalyzedFile(PATH, "h1", tokens, sentences, paragraphs, "hash")
    lineage_s0 = SentenceLineage(
        PATH,
        0,
        (TaintRoot("c1", "claude", PATH, 0, ("rewritten", "sentence", "continues")),),
        # every signal well above threshold: still descended.
        ((DescentSignals(0.30, 0.60, 0.60),),),
        (),
        ((1, 3),),  # tokens 1 and 3 survive; 2 did not
    )
    commits = (CommitInfo("h1", "2026-01-01T00:00:00Z", "human", "watcher"),)
    return AnalysisResult("h1", (file,), commits, (), (lineage_s0,))


# --- The four mandated tests (brief Step 1), verbatim -----------------------


def test_rendered_page_references_no_external_resources(sample_result):
    """A strict offline document: no CDN, no fonts, no remote images."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    assert not _EXTERNAL.search(html)


def test_rendered_page_marks_agent_spans_and_unknown_spans_differently(sample_result):
    html = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    assert 'class="origin-claude"' in html
    assert 'class="origin-unknown"' in html


def test_rendered_page_is_byte_stable_for_the_same_result(sample_result):
    """The viewer is a pure function of engine output — the golden-file contract."""
    first = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    second = render(sample_result, "drafts/a.md", THRESHOLDS, ("claude", "codex"))
    assert first == second


def test_rendered_page_escapes_prose_that_looks_like_markup(sample_result_with_html):
    html = render(sample_result_with_html, "drafts/a.md", THRESHOLDS, ("claude",))
    assert "<script>" not in html


# --- Supplementary coverage --------------------------------------------------


def test_no_script_src_or_external_stylesheet_anywhere(sample_result):
    """Belt-and-braces beyond the mandated regex: no local *or* remote refs."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    assert "<link " not in html
    assert re.search(r"<script[^>]*\bsrc\s*=", html) is None
    assert "@import" not in html


def test_agent_tokens_without_a_lineage_record_are_still_highlighted(sample_result):
    """Binding ruling #1: highlighting comes from token origins, never lineage."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    # Sentence 0 is pure-claude with NO lineage record for it at all.
    match = re.search(r'<span[^>]*class="origin-claude"[^>]*>([^<]*)</span>', html)
    assert match is not None
    assert "wrote this sentence" in match.group(1)


def test_mixed_origin_sentence_gets_the_mixed_class(sample_result):
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    assert 'class="origin-mixed"' in html


def test_descended_sentence_carries_descended_class_and_data_signal(sample_result):
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    assert 'class="origin-human descended"' in html
    assert 'data-signal="0.900"' in html


def test_detail_dataset_labels_normalized_root_and_ancestor_text(sample_result):
    """Binding ruling #2: normalized text must be labelled, not silently shown."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    payload = _extract_dataset(html)
    detail = payload["sentences"]["2"]
    assert detail["has_lineage"] is True
    assert detail["sentence"] == "Human revised the phrasing carefully."
    root = detail["roots"][0]
    assert root["text"] == "claude originally wrote something different"
    assert root["descended"] is True
    assert root["signals"][0] == {
        "survival": 0.10,
        "edit_similarity": 0.30,
        "vocabulary": 0.90,
    }
    ancestor = detail["ancestry"][0]
    assert ancestor["text"] == "earlier claude draft"
    assert "commit" in ancestor and "commit" in root


def test_dataset_json_survives_round_trip_after_unescaping(sample_result_with_html):
    """The `<` -> \\u003c escape must be reversible: valid JSON underneath."""
    html = render(sample_result_with_html, "drafts/a.md", THRESHOLDS, ("claude",))
    payload = _extract_dataset(html)
    assert payload["sentences"]["0"]["sentence"] == "<script>alert(1)</script>"


def test_legend_explains_every_treatment(sample_result):
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    for needle in (
        "origin-claude",
        "origin-codex",
        "origin-unknown",
        "origin-human",
        "origin-mixed",
        "descended",
        "hull",
    ):
        assert needle in html


def test_mode_toggles_are_present_as_data_attribute_switches(sample_result):
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    assert 'data-mode="blame"' in html
    assert 'data-mode-select="audit"' in html or 'data-mode="audit"' in html
    assert 'data-mode-select="worklist"' in html or 'data-mode="worklist"' in html


def test_render_raises_for_a_path_not_in_the_result(sample_result):
    with pytest.raises(ValueError):
        render(sample_result, "drafts/missing.md", THRESHOLDS, HOOKED_AGENTS)


def test_render_index_lists_surviving_tokens_and_open_descent_and_links(sample_result):
    html = render_index(sample_result, THRESHOLDS, HOOKED_AGENTS)
    assert not _EXTERNAL.search(html)
    # 6 claude tokens survive (5 in sentence 0 + 1 in sentence 3); one sentence
    # (index 2) has an open (still-descended) lineage record. Scoped to the
    # table row itself (not `\b6\b`/`\b1\b` anywhere in the whole document —
    # a wrong count elsewhere, e.g. in unrelated CSS/markup, must not pass).
    tbody = re.search(r"<tbody>(.*?)</tbody>", html, re.S)
    assert tbody is not None
    row = re.search(r"<tr>(.*?)</tr>", tbody.group(1), re.S)
    assert row is not None
    cells = re.findall(r"<td>(.*?)</td>", row.group(1), re.S)
    assert len(cells) == 3
    assert "drafts__a.md.html" in cells[0]
    assert cells[1].strip() == "6"
    assert cells[2].strip() == "1"


def test_render_index_is_byte_stable(sample_result):
    first = render_index(sample_result, THRESHOLDS, HOOKED_AGENTS)
    second = render_index(sample_result, THRESHOLDS, HOOKED_AGENTS)
    assert first == second


def test_write_single_path_returns_that_page_and_still_builds_an_index(sample_result, tmp_path):
    class _Cfg:
        thresholds = THRESHOLDS
        agents = {"human": "H", "unknown": "U", "claude": "C", "codex": "X"}

    out_dir = tmp_path / "report"
    entry = write(sample_result, _Cfg(), (PATH,), out_dir)

    assert entry == out_dir / "drafts__a.md.html"
    assert entry.exists()
    assert (out_dir / "index.html").exists()


def test_write_all_paths_returns_the_index(sample_result, tmp_path):
    class _Cfg:
        thresholds = THRESHOLDS
        agents = {"human": "H", "unknown": "U", "claude": "C", "codex": "X"}

    out_dir = tmp_path / "report"
    entry = write(sample_result, _Cfg(), (), out_dir)

    assert entry == out_dir / "index.html"
    assert (out_dir / "drafts__a.md.html").exists()


def _extract_dataset(html: str) -> dict:
    match = re.search(
        r'<script type="application/json"[^>]*>(.*?)</script>', html, re.S
    )
    assert match is not None, "no embedded application/json dataset block found"
    raw = match.group(1)
    assert "<" not in raw, "raw script content must never contain a literal '<'"
    return json.loads(raw)


def _balanced_block(html: str, marker: str) -> str:
    """Extract the brace-balanced body following `marker {` (e.g. an
    `@media` block) — a naive non-greedy regex would stop at the first
    inner rule's closing `}`, not the block's own."""
    start = html.index(marker)
    open_brace = html.index("{", start) + 1
    depth = 1
    i = open_brace
    while depth > 0:
        if html[i] == "{":
            depth += 1
        elif html[i] == "}":
            depth -= 1
        i += 1
    return html[open_brace : i - 1]


# --- Fix round 1 (review findings) ------------------------------------------


def test_print_stylesheet_keeps_the_legend_visible(sample_result):
    """Review finding: the legend must survive printing.

    It keys every non-colour treatment (border style/pattern), which the
    design goal explicitly promises still works on a printed page. Only the
    interactive chrome (mode toggle, click-to-inspect panel, ranked jump
    list) is dropped for print.
    """
    for html in (
        render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS),
        render_index(sample_result, THRESHOLDS, HOOKED_AGENTS),
    ):
        # A dedicated print-only legend block exists, immediately followed
        # by real legend rows (not just an empty shell) before the next
        # major section of the page.
        marker = html.index('<div class="legend-print">')
        next_section = min(
            index
            for index in (html.find("<section", marker), html.find('<div class="reading-pane"', marker))
            if index != -1
        )
        assert "legend-row" in html[marker:next_section]
        assert "origin-claude" in html[marker:next_section]

        print_css = re.sub(r"/\*.*?\*/", "", _balanced_block(html, "@media print"), flags=re.S)
        # Interactive chrome is dropped...
        assert re.search(r"aside\.side[^{]*\{[^}]*display:\s*none", print_css)
        assert re.search(r"\.modebar[^{]*\{[^}]*display:\s*none", print_css)
        # ...but the print legend block is explicitly kept visible, and nothing
        # in the print stylesheet hides it (it lives outside <aside>, so the
        # blanket aside.side rule above cannot catch it either).
        assert re.search(r"\.legend-print\s*\{[^}]*display:\s*block", print_css)
        assert not re.search(r"\.legend-print[^{]*\{[^}]*display:\s*none", print_css)


def test_footer_states_descent_is_advisory_and_audit_is_authoritative(sample_result):
    """Fix round 3 (final review, item 3): 15/20 `descended=False` verdicts on
    the real draft were artefacts -- "not descended" invites reading as
    "cleaned", the wrong inference. Both page shapes must carry the same
    advisory framing that `attr lineage`'s text output now carries."""
    for html in (
        render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS),
        render_index(sample_result, THRESHOLDS, HOOKED_AGENTS),
    ):
        assert "advisory" in html.lower()
        assert "attr audit" in html.lower()


def test_header_stamps_the_ledger_tip_for_provenance(sample_result):
    """Fix round 3 (final review, item 4): `attr view` writes a durable file
    the user may reopen days later with no indication of what it was
    generated from. Both page shapes must stamp `result.ledger_tip`."""
    for html in (
        render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS),
        render_index(sample_result, THRESHOLDS, HOOKED_AGENTS),
    ):
        assert sample_result.ledger_tip in html


def test_detail_panel_js_renders_an_empty_frontier_signal_as_na(sample_result):
    """Fix round 3 (final review, item 2): the viewer's detail panel is the
    other rendering site named by the review, alongside the TSV/text
    renderers -- same defect (0.000 reads as barely descended for the
    freshest-possible case), same render-layer-only fix."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    assert "fmtSignal" in html
    assert '"n/a"' in html


def test_the_viewer_highlights_the_hull(sample_result_with_partial_hull):
    """Layer 2b: the hull is nested INSIDE the existing Layer-1 origin span,
    never merged into its `class` attribute -- keeping token-origin colouring
    (forensic, unthresholded) structurally distinct from the hull (descent,
    threshold-governed)."""
    html = render(sample_result_with_partial_hull, PATH, THRESHOLDS, HOOKED_AGENTS)
    assert 'class="hull"' in html
    # The outer sentence span keeps its own untouched class attribute --
    # hull nesting must not add a class onto it.
    assert 'class="origin-human descended"' in html


def test_hull_span_wraps_only_the_surviving_tokens_not_the_whole_sentence(
    sample_result_with_partial_hull,
):
    html = render(sample_result_with_partial_hull, PATH, THRESHOLDS, HOOKED_AGENTS)
    hull_match = re.search(r'<span class="hull">([^<]*)</span>', html)
    assert hull_match is not None
    hulled_text = hull_match.group(1)
    assert "rewritten" in hulled_text
    assert "sentence" in hulled_text
    assert "continues" in hulled_text
    # tokens outside the descendant extrema are not swallowed into the hull.
    assert "The" not in hulled_text
    assert "here" not in hulled_text
    # the outer sentence span still renders the full, untruncated sentence.
    full_sentence = re.search(
        r'<span id="s-0"[^>]*>(.*?)</span>\s*</p>', html, re.S
    )
    assert full_sentence is not None
    assert "The" in full_sentence.group(1)
    assert "here" in full_sentence.group(1)


def test_dataset_json_embeds_the_hull_offsets(sample_result_with_partial_hull):
    """Brief: "Emit the hull offsets into the embedded JSON" -- the detail
    panel's dataset carries the same `hull_start`/`hull_end` the DOM span
    renders from, via `reports._sentence_hull` (Task 12's single hull
    definition), never re-derived here."""
    html = render(sample_result_with_partial_hull, PATH, THRESHOLDS, HOOKED_AGENTS)
    payload = _extract_dataset(html)
    detail = payload["sentences"]["0"]
    assert detail["hull_start"] == 10
    assert detail["hull_end"] == 39


def test_sentence_with_no_hull_renders_no_hull_span(sample_result):
    """`sample_result`'s sentence 2 carries a lineage record but no recorded
    descendants (`descendants` omitted -- defaults to `()`), so its hull is
    `None`/`None`: nothing to highlight, and the sentence renders exactly as
    it did before hull support existed."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    payload = _extract_dataset(html)
    assert payload["sentences"]["2"]["hull_start"] is None
    assert payload["sentences"]["2"]["hull_end"] is None
    assert 'class="hull"' not in html


def test_legend_describes_the_hull_distinctly_from_descended(sample_result):
    """The legend must explain hull as its own row, not folded into the
    existing `descended` row's note -- Layer 1 vs Layer 2 vs the hull inside
    Layer 2 must each read as a distinct concept."""
    html = render(sample_result, "drafts/a.md", THRESHOLDS, HOOKED_AGENTS)
    assert "legend-swatch hull" in html


def test_viewer_open_descent_gate_is_the_shared_reports_helper():
    """Review finding: viewer.py must not carry its own copy of the gate.

    Pins both modules to the SAME function object (via import, not a
    structurally-similar reimplementation) so a future retune of the rule in
    `reports.py` cannot silently fail to reach the viewer.
    """
    import attribution.viewer as viewer_module
    from attribution.reports import _is_open_descent

    assert viewer_module._is_open_descent is _is_open_descent


def test_uncertain_prose_is_never_rendered_as_the_author_s_own(tmp_path):
    """`uncertain` must not look like human prose in the reading pane.

    `config.RESERVED_AGENT_STATES` gained a third state for capture outages.
    `_origin_class` gives it its own class, but a class with no rule inherits
    nothing and renders identically to the author's own writing -- a false
    clean in the one view that is read as prose rather than as a report.
    """
    tokens = (
        _tok(0, "Written", 0, 7, "uncertain", "c-gap", 1),
        _tok(1, "during", 8, 14, "uncertain", "c-gap", 1),
        _tok(2, "an", 15, 17, "uncertain", "c-gap", 1),
        _tok(3, "outage", 18, 24, "uncertain", "c-gap", 1),
        _tok(4, ".", 24, 25, "uncertain", "c-gap", 1),
    )
    file = AnalyzedFile(
        PATH,
        "c-gap",
        tokens,
        (Unit("sentence", 0, 5, "s0"),),
        (Unit("paragraph", 0, 5, "pA"),),
        "hash",
    )
    result = AnalysisResult(
        "c-gap",
        (file,),
        (CommitInfo("c-gap", "2026-01-01T00:00:00Z", "uncertain", "watcher"),),
        (),
    )
    html = render(result, PATH, THRESHOLDS, HOOKED_AGENTS)

    assert 'class="origin-uncertain"' in html
    stylesheet = html.split("<style>")[1].split("</style>")[0]
    rule = re.search(
        r"\.reading-pane span\.origin-uncertain\s*\{([^}]*)\}", stylesheet
    )
    assert rule is not None, "an uncertain span must carry a visible treatment"
    assert "background" in rule.group(1) or "border" in rule.group(1)
    # And the legend must say what the treatment means.
    assert "legend-swatch origin-uncertain" in html


def test_an_unstyled_origin_class_still_gets_a_visible_treatment(sample_result):
    """A catch-all keeps a newly configured agent from rendering as clean.

    Over-marking is the safe direction; a class the stylesheet has never heard
    of must not fall through to looking like the author's own prose.
    """
    html = render(sample_result, PATH, THRESHOLDS, HOOKED_AGENTS)
    stylesheet = html.split("<style>")[1].split("</style>")[0]

    assert re.search(
        r"\.reading-pane span\[data-index\](?::not\(\.origin-[a-z]+\))+\s*\{",
        stylesheet,
    )
