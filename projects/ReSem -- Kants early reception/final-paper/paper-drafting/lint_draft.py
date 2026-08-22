#!/usr/bin/env python3
"""Pre-build syntax checker for the DraftDown drafting dialect.

The draft is Markdown plus a few local conventions (fenced ```draftnote /
```keepnote blocks, inline `? ...` / `draftnote ...` notes, `^[...]` inline
footnotes, CriticMarkup). Several of these silently mis-compile if malformed —
e.g. a ```draftnote block with no blank line before it gets folded into the
preceding footnote and then renders as an undefined `Shaded` LaTeX environment,
which aborts the run and drops the bibliography. This module catches those
problems before pandoc/latex ever runs.

Architecture (deliberately LSP-shaped so new checks are cheap to add):

    Diagnostic   one finding: a range, a severity, a stable `code`, a message.
    Document     the parsed source: raw text, lines, and precomputed structure
                 (frontmatter span, fenced-block spans, a "prose stream" with
                 frontmatter/fences blanked out, and inline-code masking).
    RULES        a registry of check functions `(Document) -> Iterable[Diagnostic]`.

To add a rule: write `def rule_x(doc): ...` yielding Diagnostics and append it to
RULES (or use the @rule decorator). Nothing else needs to change.
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional


# --------------------------------------------------------------------------- #
# Core types
# --------------------------------------------------------------------------- #

class Severity:
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    _RANK = {ERROR: 0, WARNING: 1, INFO: 2}


# --------------------------------------------------------------------------- #
# Terminal styling (ANSI, with graceful plain-text fallback)
# --------------------------------------------------------------------------- #

_ANSI = {
    "reset": "\033[0m", "bold": "\033[1m", "dim": "\033[2m", "italic": "\033[3m",
    "red": "\033[31m", "green": "\033[32m", "yellow": "\033[33m",
    "blue": "\033[34m", "cyan": "\033[36m",
}

# (colour, glyph) per severity
_SEVERITY_STYLE = {
    Severity.ERROR: ("red", "✗"),
    Severity.WARNING: ("yellow", "⚠"),
    Severity.INFO: ("blue", "ℹ"),
}


def supports_color(stream) -> bool:
    """Honour NO_COLOR / FORCE_COLOR, otherwise colour only when writing a TTY."""
    if os.environ.get("NO_COLOR") is not None:
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return bool(getattr(stream, "isatty", lambda: False)())


def _style(text: str, *names: str, enabled: bool = True) -> str:
    if not enabled or not names:
        return text
    return "".join(_ANSI[n] for n in names) + text + _ANSI["reset"]


def _emphasize(message: str, enabled: bool) -> str:
    """Render `code` spans in a message as bold and _emphasis_ as italic."""
    message = re.sub(r"`([^`]+)`", lambda m: _style(m.group(1), "bold", enabled=enabled), message)
    message = re.sub(r"_([^_]+)_", lambda m: _style(m.group(1), "italic", enabled=enabled), message)
    return message


@dataclass(frozen=True)
class Diagnostic:
    line: int               # 1-based start line
    col: int                # 1-based start column
    severity: str
    code: str               # stable identifier, e.g. "block-note-blank-line"
    message: str
    end_line: Optional[int] = None
    end_col: Optional[int] = None
    source: str = "draftlint"

    def format(self, path: str, color: bool = False) -> str:
        sev_color, glyph = _SEVERITY_STYLE.get(self.severity, ("", "•"))
        loc = (
            _style(path, "dim", enabled=color) + _style(":", "dim", enabled=color)
            + _style(str(self.line), "bold", enabled=color) + _style(":", "dim", enabled=color)
            + _style(str(self.col), "bold", enabled=color)
        )
        sev = _style(f"{glyph} {self.severity}", sev_color, "bold", enabled=color)
        msg = _emphasize(self.message, color)
        code = _style(f"[{self.code}]", "dim", "italic", enabled=color)
        return f"{loc}  {sev}  {msg}  {code}"


@dataclass
class FencedBlock:
    open_line: int          # 1-based
    close_line: Optional[int]  # 1-based, or None if never closed
    info: str               # info string after the fence, lowercased & stripped
    fence_char: str


class Document:
    """Parsed view of a draft source, shared across rules."""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.split("\n")
        self.frontmatter_range = self._find_frontmatter()
        self.fences = self._scan_fences()
        self.prose = self._build_prose_stream()
        self.prose_no_code = mask_inline_code(self.prose)

    # -- frontmatter (leading YAML between --- lines) -- #
    def _find_frontmatter(self):
        if not self.lines or self.lines[0].strip() != "---":
            return None
        for i in range(1, len(self.lines)):
            if self.lines[i].strip() in ("---", "..."):
                return (1, i + 1)  # 1-based inclusive line span
        return None

    # -- fenced code blocks (``` or ~~~) -- #
    def _scan_fences(self) -> List[FencedBlock]:
        fences: List[FencedBlock] = []
        fm = self.frontmatter_range
        open_fence = None  # (line_idx, char, length, info)
        for idx, line in enumerate(self.lines):
            lineno = idx + 1
            if fm and fm[0] <= lineno <= fm[1]:
                continue
            m = re.match(r"^(\s*)(`{3,}|~{3,})(.*)$", line)
            if not m:
                continue
            fence = m.group(2)
            char = fence[0]
            length = len(fence)
            info = m.group(3).strip()
            if open_fence is None:
                open_fence = (idx, char, length, info)
            else:
                # A closing fence: same char, >= length, no info string.
                o_idx, o_char, o_len, o_info = open_fence
                if char == o_char and length >= o_len and info == "":
                    fences.append(FencedBlock(o_idx + 1, lineno, o_info.lower(), o_char))
                    open_fence = None
                # else: a fence line inside the block (e.g. nested) — ignore.
        if open_fence is not None:
            o_idx, o_char, o_len, o_info = open_fence
            fences.append(FencedBlock(o_idx + 1, None, o_info.lower(), o_char))
        return fences

    def _in_fence_body(self, lineno: int) -> bool:
        for f in self.fences:
            end = f.close_line if f.close_line else len(self.lines)
            if f.open_line <= lineno <= end:
                return True
        return False

    def _build_prose_stream(self) -> str:
        """Text with frontmatter + fenced blocks replaced by blank lines.

        Line numbers are preserved so diagnostic positions stay accurate.
        """
        fm = self.frontmatter_range
        out = []
        for idx, line in enumerate(self.lines):
            lineno = idx + 1
            if fm and fm[0] <= lineno <= fm[1]:
                out.append("")
            elif self._in_fence_body(lineno):
                out.append("")
            else:
                out.append(line)
        return "\n".join(out)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

import sys
import os

SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'scripts'))
sys.path.insert(0, SCRIPTS_DIR)
# DraftDown lives in scripts/public/ and is published separately.
sys.path.insert(0, os.path.join(SCRIPTS_DIR, 'public', 'draftdown'))
import draftdown  # type: ignore[import-not-found]  # resolved at runtime via SCRIPTS_DIR

def mask_inline_code(text: str) -> str:
    """Replace all inline code spans (including inline draftnotes) with spaces.

    Inline draftnotes (`? ...` and `draftnote ...`) are commentary that gets
    stripped before rendering, so footnote references and other syntax inside
    them should not be checked by lint rules.
    """
    return re.sub(
        r'(?<!`)`((?:(?!\n\n)[^`])+)`(?!`)',
        lambda m: "`" + " " * len(m.group(1)) + "`",
        text,
    )


def offset_to_linecol(text: str, offset: int):
    """Convert a 0-based char offset into 1-based (line, col)."""
    prefix = text[:offset]
    line = prefix.count("\n") + 1
    col = offset - (prefix.rfind("\n")) if "\n" in prefix else offset + 1
    return line, col


def iter_paragraphs(prose: str):
    """Yield (start_offset, paragraph_text) split on blank lines."""
    for m in re.finditer(r"[^\n]+(?:\n[^\n]+)*", prose):
        yield m.start(), m.group(0)


def strippable_inline_spans(text: str) -> List[tuple]:
    """Char intervals (start, end) for inline elements *deleted* before rendering:
    inline `? ...` / `draftnote ...` notes and `^[ ... ]` inline footnotes.

    Used to reconstruct the text the reader actually sees, so a rule can spot
    artefacts (e.g. a space left stranded before punctuation) that exist only
    after these spans are removed.
    """
    spans: List[tuple] = []
    for m in draftdown.RE_INLINE_DRAFTNOTE.finditer(text):
        spans.append((m.start(), m.end()))
    n = len(text)
    i = 0
    while i < n - 1:
        if text[i] == "^" and text[i + 1] == "[":  # ^[...] inline footnote
            depth = 0
            j = i + 1
            while j < n:
                if text[j] == "[":
                    depth += 1
                elif text[j] == "]":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                elif text[j : j + 2] == "\n\n":
                    break
                j += 1
            spans.append((i, j))
            i = j
            continue
        i += 1
    return spans


def render_with_map(text: str):
    """Delete strippable inline spans; return (rendered_text, offset_map).

    `offset_map[k]` is the offset in `text` of rendered character `k`, so a rule
    can run on the rendered text yet still report positions in the source.
    """
    spans = strippable_inline_spans(text)
    deleted = bytearray(len(text))
    for s, e in spans:
        for k in range(s, min(e, len(text))):
            deleted[k] = 1
    out: List[str] = []
    omap: List[int] = []
    for k, ch in enumerate(text):
        if not deleted[k]:
            out.append(ch)
            omap.append(k)
    return "".join(out), omap


# --------------------------------------------------------------------------- #
# Rule registry
# --------------------------------------------------------------------------- #

RULES: List[Callable[[Document], Iterable[Diagnostic]]] = []


def rule(fn):
    RULES.append(fn)
    return fn


@rule
def rule_block_note_blank_lines(doc: Document) -> Iterable[Diagnostic]:
    """```draftnote / ```keepnote blocks must be set off by blank lines.

    Without a blank line before the opening fence the block is absorbed into the
    preceding paragraph/footnote and mis-compiles.
    """
    for f in doc.fences:
        if f.info not in ("draftnote", "keepnote"):
            continue
        before = doc.lines[f.open_line - 2] if f.open_line >= 2 else ""
        if f.open_line >= 2 and before.strip() != "":
            yield Diagnostic(
                f.open_line, 1, Severity.ERROR, "block-note-blank-line",
                f"```{f.info} block must be preceded by a blank line "
                f"(line {f.open_line - 1} is not blank); it will otherwise be "
                f"folded into the preceding block.",
            )
        if f.close_line is not None:
            after = doc.lines[f.close_line] if f.close_line < len(doc.lines) else ""
            if f.close_line < len(doc.lines) and after.strip() != "":
                yield Diagnostic(
                    f.close_line, 1, Severity.ERROR, "block-note-blank-line",
                    f"```{f.info} block must be followed by a blank line "
                    f"(line {f.close_line + 1} is not blank).",
                )


@rule
def rule_unclosed_fence(doc: Document) -> Iterable[Diagnostic]:
    """Every opening fence needs a matching closing fence."""
    for f in doc.fences:
        if f.close_line is None:
            label = f"```{f.info}" if f.info else "```"
            yield Diagnostic(
                f.open_line, 1, Severity.ERROR, "unclosed-fence",
                f"Fenced block opened here ({label}) is never closed.",
            )


@rule
def rule_backticks_in_block_note(doc: Document) -> Iterable[Diagnostic]:
    """Backticks inside a ```draftnote body are fragile for the counting tools.
    Every word-counting pass has to strip inline code spans, and a note body's
    backticks can pair with the fence lines rather than with each other. That
    corrupts the fence, the note stops being recognised as a note, and its whole
    body is counted as body prose -- which now shows up directly in the closing
    word-count statement generate_draft.py prints. wordcount_toc.py and
    draftdown.py extract fences line-wise and are immune, so this is a practice
    warning rather than a live miscount. An *odd* number of backticks is the
    dangerous case and is reported as an error.
    """
    for f in doc.fences:
        if f.info not in ("draftnote", "keepnote"):
            continue
        end = f.close_line if f.close_line else len(doc.lines)
        body_lines = list(enumerate(doc.lines[f.open_line:end - 1], start=f.open_line + 1))
        total = sum(line.count("`") for _, line in body_lines)
        if not total:
            continue
        first = next((n for n, line in body_lines if "`" in line), f.open_line)
        if total % 2:
            yield Diagnostic(
                first, 1, Severity.ERROR, "unbalanced-backtick-in-block-note",
                f"Odd number of backticks ({total}) inside this ```{f.info} block. "
                f"An unclosed span here can pair with the closing fence and make "
                f"the whole note count as body prose. Close the span or drop the "
                f"backticks.",
            )
        else:
            yield Diagnostic(
                first, 1, Severity.WARNING, "backtick-in-block-note",
                f"{total} backticks inside this ```{f.info} block. Harmless for "
                f"the current counters, but fragile for any regex-based pass — "
                f"prefer writing [^id] and ? notes without backticks inside a "
                f"fenced note.",
            )


@rule
def rule_heading_in_block_note(doc: Document) -> Iterable[Diagnostic]:
    """An ATX heading inside a fenced note is fragile for the counting tools.
    The concern is that a heading line inside a draftnote becomes a real section
    in a line-wise parse, so every word after it is attributed to the wrong
    heading in the per-section TOC the word ledger reads.

    Reported as a WARNING here, not an ERROR as in the Philosophy of God port:
    the shared wordcount_toc.py IS fence-aware (verified 2026-08-18 -- a heading
    inside a fenced draftnote produces no phantom section, and its words land
    under Draftnotes), so there is no live miscount to block a build over. This
    draft's opening draftnote uses ### headings deliberately. Raise this back to
    ERROR if a regex-based pass is added that reads headings without tracking
    fences.
    """
    for f in doc.fences:
        if f.info not in ("draftnote", "keepnote"):
            continue
        end = f.close_line if f.close_line else len(doc.lines)
        for n, line in enumerate(doc.lines[f.open_line:end - 1], start=f.open_line + 1):
            if re.match(r"^\s{0,3}#{1,6}\s", line):
                yield Diagnostic(
                    n, 1, Severity.WARNING, "heading-in-block-note",
                    f"Heading-like line inside a ```{f.info} block. Harmless for "
                    f"the current fence-aware counters, but fragile for any "
                    f"regex-based pass — prefer **bold** for note headings.",
                )


@rule
def rule_stray_code_fence(doc: Document) -> Iterable[Diagnostic]:
    """Fenced blocks that aren't draft/keep notes render as code listings."""
    for f in doc.fences:
        if f.close_line is None:
            continue
        if f.info not in ("draftnote", "keepnote"):
            shown = f.info or "(no language)"
            yield Diagnostic(
                f.open_line, 1, Severity.WARNING, "stray-code-fence",
                f"Fenced code block '{shown}' will render as a verbatim code "
                f"listing. If this was meant as a note use ```draftnote.",
            )


@rule
def rule_inline_footnote_brackets(doc: Document) -> Iterable[Diagnostic]:
    """`^[ ... ]` inline footnotes must close before a blank line."""
    text = doc.prose_no_code
    i = 0
    n = len(text)
    while i < n - 1:
        if text[i] == "^" and text[i + 1] == "[":
            depth = 0
            j = i + 1
            closed = False
            while j < n:
                if text[j] == "[":
                    depth += 1
                elif text[j] == "]":
                    depth -= 1
                    if depth == 0:
                        closed = True
                        break
                elif text[j : j + 2] == "\n\n":
                    break
                j += 1
            if not closed:
                line, col = offset_to_linecol(text, i)
                yield Diagnostic(
                    line, col, Severity.ERROR, "unclosed-inline-footnote",
                    "Inline footnote `^[` is not closed before the end of the "
                    "paragraph (a missing `]` will eat the rest of the document).",
                )
            i = j
        i += 1


@rule
def rule_inline_backticks(doc: Document) -> Iterable[Diagnostic]:
    """Odd number of backticks in a paragraph = an unclosed inline-code span."""
    for start, para in iter_paragraphs(doc.prose):
        # Count backtick runs; an inline span needs matching run lengths.
        runs = re.findall(r"`+", para)
        if not runs:
            continue
        unmatched = []
        for r in runs:
            if unmatched and unmatched[-1] == len(r):
                unmatched.pop()
            else:
                unmatched.append(len(r))
        if unmatched:
            # Locate the first stray run for the position.
            m = re.search(r"`+", para)
            off = start + (m.start() if m else 0)
            line, col = offset_to_linecol(doc.prose, off)
            yield Diagnostic(
                line, col, Severity.WARNING, "stray-backtick",
                "Unbalanced backtick(s) in this paragraph — an inline code span "
                "or `? ...` note may be missing its closing backtick.",
            )


@rule
def rule_footnote_references(doc: Document) -> Iterable[Diagnostic]:
    """Reference footnotes `[^id]` must have exactly one matching `[^id]:` def."""
    text = doc.prose_no_code
    defs: dict[str, List[int]] = {}
    uses: dict[str, int] = {}
    for m in re.finditer(r"(?m)^\s*\[\^([^\]]+)\]:", text):
        defs.setdefault(m.group(1), []).append(offset_to_linecol(text, m.start())[0])
    # Uses: any [^id] not preceded by a backslash (escaped \[...\] is literal
    # prose, not a reference). A use may be followed by ':' as ordinary
    # punctuation, so we identify definitions by line-start position instead.
    for m in re.finditer(r"(?<!\\)\[\^([^\]\\]+)\]", text):
        line = offset_to_linecol(text, m.start())[0]
        stripped = doc.lines[line - 1].lstrip() if line - 1 < len(doc.lines) else ""
        if stripped.startswith(f"[^{m.group(1)}]:"):
            continue  # this match is the definition itself
        uses.setdefault(m.group(1), line)
    for fid, lines in defs.items():
        if len(lines) > 1:
            yield Diagnostic(
                lines[1], 1, Severity.ERROR, "duplicate-footnote-def",
                f"Footnote [^{fid}] is defined more than once "
                f"(lines {', '.join(map(str, lines))}).",
            )
    for fid, line in uses.items():
        if fid not in defs:
            yield Diagnostic(
                line, 1, Severity.ERROR, "undefined-footnote",
                f"Footnote reference [^{fid}] has no [^{fid}]: definition.",
            )
    for fid, lines in defs.items():
        if fid not in uses:
            yield Diagnostic(
                lines[0], 1, Severity.WARNING, "unused-footnote-def",
                f"Footnote [^{fid}] is defined but never referenced.",
            )


@rule
def rule_criticmarkup_balance(doc: Document) -> Iterable[Diagnostic]:
    """CriticMarkup spans must be balanced: {++ ++} {-- --} {== ==} {>> <<} {~~ ~~}."""
    text = doc.prose_no_code
    pairs = [
        (r"\{\+\+", r"\+\+\}", "{++ ++}"),
        (r"\{--", r"--\}", "{-- --}"),
        (r"\{==", r"==\}", "{== ==}"),
        (r"\{>>", r"<<\}", "{>> <<}"),
        (r"\{~~", r"~~\}", "{~~ ~~}"),
    ]
    for open_pat, close_pat, label in pairs:
        opens = list(re.finditer(open_pat, text))
        closes = len(re.findall(close_pat, text))
        if len(opens) != closes:
            first = opens[0] if opens else None
            line, col = offset_to_linecol(text, first.start()) if first else (1, 1)
            yield Diagnostic(
                line, col, Severity.WARNING, "criticmarkup-unbalanced",
                f"Unbalanced CriticMarkup {label}: {len(opens)} opener(s) vs "
                f"{closes} closer(s).",
            )


@rule
def rule_stray_space_before_punct(doc: Document) -> Iterable[Diagnostic]:
    """Flag a space before `.,;:` in the *rendered* text.

    When an inline `? ...` note or `^[...]` footnote sits between a word and its
    punctuation, stripping it leaves the space stranded — `word .` — in the
    output. The artefact is invisible in the source view (the note is still
    there), so it slips through to the PDF. We reconstruct the rendered text by
    deleting the strippable spans, then look for a space hugging punctuation.
    """
    rendered, omap = render_with_map(doc.prose)
    for m in re.finditer(r"\S[ \t]+([.,;:])", rendered):
        orig = omap[m.start(1)]
        line, col = offset_to_linecol(doc.prose, orig)
        yield Diagnostic(
            line, col, Severity.WARNING, "stray-space-before-punct",
            f"Space before '{m.group(1)}' in the rendered text — usually a stripped "
            f"inline note leaving its space behind. Move the '{m.group(1)}' to hug "
            f"the preceding word.",
        )


@rule
def rule_footnote_in_footnote(doc: Document) -> Iterable[Diagnostic]:
    """`^[...]` inline footnotes may not nest inside another footnote.

    Pandoc forbids footnotes within footnotes: an `^[...]` inside a named
    footnote definition (`[^id]: ... ^[...] ...`) or inside another `^[...]`
    is dropped or aborts the build. Inline `? ...` / `draftnote ...` notes are
    fine inside footnotes — they are stripped before pandoc — so we run on
    `prose_no_code` (which masks them out) and never flag them.
    """
    text = doc.prose_no_code
    def_regions = [(m.start(), m.end())
                   for m in draftdown.RE_REF_FOOTNOTE_DEF.finditer(text)]

    def in_named_def(pos: int) -> bool:
        return any(s <= pos < e for s, e in def_regions)

    n = len(text)
    i = 0
    fn_open = 0            # currently-open inline footnotes (^[ … )
    stack: List[str] = []  # 'fn' or 'br', so we know which ] closes a footnote
    while i < n:
        c = text[i]
        if c == "^" and i + 1 < n and text[i + 1] == "[":
            if fn_open > 0 or in_named_def(i):
                where = ("inside another inline footnote `^[...]`"
                         if fn_open > 0 else "inside a named footnote definition")
                line, col = offset_to_linecol(text, i)
                yield Diagnostic(
                    line, col, Severity.ERROR, "footnote-in-footnote",
                    f"Inline footnote `^[ … ]` {where}. Pandoc does not allow "
                    f"footnotes within footnotes — the inner note will be dropped "
                    f"or abort the build. Move it out, or make it a `? …` draft "
                    f"note if it is only commentary.",
                )
            stack.append("fn")
            fn_open += 1
            i += 2
            continue
        if c == "[":
            stack.append("br")
            i += 1
            continue
        if c == "]":
            if stack and stack.pop() == "fn":
                fn_open -= 1
            i += 1
            continue
        if c == "\n" and i + 1 < n and text[i + 1] == "\n":
            stack.clear()      # a blank line ends any footnote scope
            fn_open = 0
            i += 1
            continue
        i += 1


# --------------------------------------------------------------------------- #
# Runner
# --------------------------------------------------------------------------- #

def lint_text(text: str) -> List[Diagnostic]:
    try:
        doc = Document(text)
    except Exception as e:  # parsing must never crash the build silently
        return [Diagnostic(1, 1, Severity.ERROR, "parse-error",
                           f"Could not parse the document: {e}")]
    diags: List[Diagnostic] = []
    for fn in RULES:
        try:
            diags.extend(fn(doc))
        except Exception as e:  # a buggy rule must not break the build
            diags.append(Diagnostic(
                1, 1, Severity.WARNING, "rule-crash",
                f"Lint rule {fn.__name__} crashed: {e}",
            ))
    diags.sort(key=lambda d: (d.line, d.col, Severity._RANK.get(d.severity, 9)))
    return diags


def lint_file(path: str) -> List[Diagnostic]:
    with open(path, encoding="utf-8") as f:
        return lint_text(f.read())


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def report(diags: List[Diagnostic], path: str, stream=sys.stdout) -> None:
    color = supports_color(stream)
    for d in diags:
        print(d.format(path, color=color), file=stream)

    errors = sum(1 for d in diags if d.severity == Severity.ERROR)
    warnings = sum(1 for d in diags if d.severity == Severity.WARNING)
    infos = sum(1 for d in diags if d.severity == Severity.INFO)

    if not diags:
        print(_style("✓ no issues found", "green", "bold", enabled=color)
              + f" in {_style(path, 'bold', enabled=color)}", file=stream)
        return

    print("", file=stream)  # blank line before the summary
    parts = []
    if errors:
        parts.append(_style(_plural(errors, "error"), "red", "bold", enabled=color))
    if warnings:
        parts.append(_style(_plural(warnings, "warning"), "yellow", "bold", enabled=color))
    if infos:
        parts.append(_style(_plural(infos, "info"), "blue", enabled=color))
    glyph, glyph_color = ("✗", "red") if errors else ("⚠", "yellow")
    print(
        _style(glyph, glyph_color, "bold", enabled=color) + " "
        + ", ".join(parts) + f" in {_style(path, 'bold', enabled=color)}",
        file=stream,
    )


def main(argv=None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="Lint a RePaper draft Markdown file.")
    p.add_argument("file", help="Markdown file to check")
    p.add_argument(
        "--max-severity", choices=["error", "warning", "info"], default="error",
        help="Exit non-zero if a diagnostic at or above this severity exists "
             "(default: error).",
    )
    args = p.parse_args(argv)

    diags = lint_file(args.file)
    report(diags, args.file)
    threshold = Severity._RANK[args.max_severity]
    return 1 if any(Severity._RANK.get(d.severity, 9) <= threshold for d in diags) else 0


if __name__ == "__main__":
    raise SystemExit(main())
