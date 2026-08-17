"""
DraftDown: A Markdown Dialect for Academic Revision and Zettelkasten Workflows.

This shared library provides the definitive parsing, transformation, and 
word-counting logic for the DraftDown dialect. It standardizes the handling of:
  - CriticMarkup ({++ ++}, {-- --}, {~~ ~> ~~}, {== ==}, {>> <<})
  - Draftnotes (```draftnote, `draftnote ...`, `? ...`)
  - Keepnotes (```keepnote)
  - Inline and Reference Footnotes
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

# =============================================================================
# REGEX CONSTANTS
# =============================================================================

# CriticMarkup
RE_CRITIC_ADD = re.compile(r'\{\+\+([\s\S]*?)\+\+\}')
RE_CRITIC_DEL = re.compile(r'\{--([\s\S]*?)--\}')
RE_CRITIC_SUB = re.compile(r'\{~~([\s\S]*?)~>([\s\S]*?)~~\}')
RE_CRITIC_HL = re.compile(r'\{==([\s\S]*?)==\}')
RE_CRITIC_COM = re.compile(r'\{>>([\s\S]*?)<<\}')

# Fenced Blocks
RE_FENCED_BLOCK = re.compile(r'(?m)^```(.*)$\n([\s\S]*?)^```\s*$')
RE_FENCED_DRAFTNOTE = re.compile(r'(?m)^```\s*draftnote(.*)$\n([\s\S]*?)^```\s*$')
RE_FENCED_KEEPNOTE = re.compile(r'(?m)^```\s*keepnote(.*)$\n([\s\S]*?)^```\s*$')

# Legacy Div-style blocks (for backward compatibility if needed)
RE_DIV_DRAFTNOTE = re.compile(r':::\s*draftnote([\s\S]*?):::')
RE_DIV_KEEPNOTE = re.compile(r':::\s*keepnote([\s\S]*?):::')

# Inline Elements
RE_INLINE_DRAFTNOTE = re.compile(r'(?<!`)`(?:draftnote|\?)\s+((?:(?!\n\n)[^`])+)`(?!`)')
RE_INLINE_FOOTNOTE = re.compile(r'\^\[([\s\S]*?)\]')
RE_REF_FOOTNOTE_DEF = re.compile(r'(?m)^\s*\[\^([^\]]+)\]:(?:[^\n]|\n(?:[ \t]+.*|\s*(?=\n|\Z)))*')

# Counting must identify inline notes before generic inline-code cleanup.  The
# left-to-right pattern deliberately permits adjacent spans such as
# `` `? first``? second` `` without pairing the middle backticks incorrectly.
_INLINE_NOTE_BODY = r'(?:(?!\n\n)[^`]|`(?:(?!\n\n)[^`])*`)*?'
_INLINE_NOTE_RE = re.compile(
    r'`(?:draftnote|\?)\s+' + _INLINE_NOTE_BODY + r'`'
)
_INLINE_NOTE_CAP = re.compile(
    r'`(?:draftnote|\?)\s+(' + _INLINE_NOTE_BODY + r')`'
)

# Headings
RE_HEADING = re.compile(r"^(#+)\s+(.*?)(?:\s*\[\d+(?:/\d+)?\])?$")
_HEADING_COUNT_RE = re.compile(
    r'(?m)^(#+\s+.*?)(?:\s*\[\d+(?:/\d+)?\])[ \t\r]*$'
)

_BLANK_PARAGRAPH_RE = re.compile(r'(?:\r\n|\n|\r)[ \t]*(?:\r\n|\n|\r)')
_REFERENCE_MARKER_RE = re.compile(r'\[\^[^\]]+\]')
_REF_FOOTNOTE_START_RE = re.compile(
    r'^[ \t]{0,3}\[\^([^\]]+)\]:[ \t]?(.*)$'
)
_FOOTNOTE_IMMEDIATE_CONTINUATION_RE = re.compile(r'^(?: +|\t)(.*)$')
_FOOTNOTE_BLOCK_CONTINUATION_RE = re.compile(r'^(?: {4}|\t)(.*)$')


# =============================================================================
# TRANSFORMERS & STRIPPERS
# =============================================================================

def strip_frontmatter(text: str) -> str:
    """Strip YAML frontmatter from the document."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip(" \t\r") != "---":
        return text
    for i in range(1, len(lines)):
        if lines[i].rstrip(" \t\r") in ("---", "..."):
            # Replace frontmatter with blank lines to preserve line numbers
            return "\n" * (i + 1) + "\n".join(lines[i + 1:])
    return text

def transform_criticmarkup(content: str, mode: str = 'render') -> str:
    """Convert CriticMarkup markers.
    
    mode='render': Output pandoc bracketed-spans.
    mode='strip': Accept changes (keep insertions, drop deletions/comments).
    """
    if mode == 'strip':
        content = RE_CRITIC_SUB.sub(r'\2', content)
        content = RE_CRITIC_ADD.sub(r'\1', content)
        content = RE_CRITIC_DEL.sub('', content)
        content = RE_CRITIC_HL.sub(r'\1', content)
        content = RE_CRITIC_COM.sub('', content)
        return content

    # Render mode
    content = RE_CRITIC_SUB.sub(lambda m: f'[{m.group(1)}]{{.criticDel}}[{m.group(2)}]{{.criticIns}}', content)
    content = RE_CRITIC_ADD.sub(r'[\1]{.criticIns}', content)
    content = RE_CRITIC_DEL.sub(r'[\1]{.criticDel}', content)
    content = RE_CRITIC_HL.sub(r'[\1]{.criticHighlight}', content)
    content = RE_CRITIC_COM.sub(r'[\1]{.criticComment}', content)
    return content

def prepare_for_pandoc(content: str) -> str:
    """Pre-process the raw DraftDown text before passing it to Pandoc.
    Converts custom dialect syntax into standard Pandoc elements (Divs/Spans)
    so the downstream Lua filters can safely and predictably style them."""
    
    # Convert Fenced Draftnotes to Pandoc native Divs (::: draftnote)
    content = RE_FENCED_DRAFTNOTE.sub(r'::: draftnote\n\1\n\2\n:::', content)
    # Convert Fenced Keepnotes to Pandoc native Divs (::: keepnote)
    content = RE_FENCED_KEEPNOTE.sub(r'::: keepnote\n\1\n\2\n:::', content)
    
    # Convert Inline Draftnotes to Pandoc bracketed Spans
    content = RE_INLINE_DRAFTNOTE.sub(r'[\1]{.draftnote-inline}', content)
    
    # Convert CriticMarkup
    content = transform_criticmarkup(content, mode='render')
    return content

def _extract_inline_notes(text: str) -> Tuple[str, List[str]]:
    """Return text without balanced ^[...] notes and the extracted note bodies."""
    output: List[str] = []
    notes: List[str] = []
    i = 0
    while i < len(text):
        if text[i:i + 2] != '^[':
            output.append(text[i])
            i += 1
            continue

        body_start = i + 2
        depth = 1
        j = body_start
        matched = False
        while j < len(text) and not _BLANK_PARAGRAPH_RE.match(text, j):
            if (
                text[j] == '\\'
                and j + 1 < len(text)
                and text[j + 1] in '[]\\'
            ):
                j += 2
                continue
            if text[j] == '[':
                depth += 1
            elif text[j] == ']':
                depth -= 1
                if depth == 0:
                    notes.append(text[body_start:j])
                    i = j + 1
                    matched = True
                    break
            j += 1

        if not matched:
            # Preserve malformed input rather than swallowing later prose.
            output.append(text[i])
            i += 1

    return ''.join(output), notes


def strip_inline_footnotes(content: str) -> str:
    """Remove ^[...] inline footnotes, correctly handling nested brackets."""
    return _extract_inline_notes(content)[0]


# =============================================================================
# WORD COUNTING ENGINE
# =============================================================================

_WORD_RE = re.compile(r"\w+(?:['’/\-‐‑]\w+)*")


def _wc(text: str) -> int:
    """Count Unicode word tokens, preserving approved internal connectors."""
    return len(_WORD_RE.findall(text))

# Private-use sentinel: never occurs in prose, never matches \w, so it is
# invisible to _wc() and safe to leave in the text between passes.
_NOTE_MARK = '\uE000'
_HIDE_OPEN = '\uE001'
_HIDE_CLOSE = '\uE002'

_FENCE_OPEN_RE = re.compile(r'^[ \t]*(`{3,}|~{3,})[ \t]*(.*?)[ \t\r]*$')
_FENCE_CLOSE_RE = re.compile(r'^\s*(`{3,}|~{3,})[ \t\r]*$')


def _extract_fences(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Pull fenced blocks out line-wise, before anything else touches backticks.

    Counting only. The render path (prepare_for_pandoc) converts fences to divs
    before touching inline spans and is unaffected.

    This has to run first: leaving a ```draftnote block in place and then running
    the inline-code stripper over it lets the block's own backticks (an `[^id]`
    reference, a nested `? comment`) pair with the fence lines, which corrupts
    the fence and makes RE_FENCED_DRAFTNOTE miss it -- the whole note then counts
    as body prose. An unterminated fence is left as ordinary text rather than
    swallowing the rest of the file.
    """
    lines = text.split('\n')
    out: List[str] = []
    store: List[Tuple[str, str]] = []
    i, n = 0, len(lines)
    while i < n:
        m = _FENCE_OPEN_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        ticks = m.group(1)
        info = m.group(2).strip()
        lang = info.split(None, 1)[0].lower() if info else ''
        j = i + 1
        while j < n:
            close = _FENCE_CLOSE_RE.match(lines[j])
            # A closing fence must use the same character and be at least
            # as long (CommonMark), or a ~~~ line could close a ``` block.
            if (close and close.group(1)[0] == ticks[0]
                    and len(close.group(1)) >= len(ticks)):
                break
            j += 1
        if j >= n:
            out.append(lines[i])
            i += 1
            continue
        if lang in ('draftnote', 'keepnote'):
            store.append((lang, '\n'.join(lines[i + 1:j])))
            out.append(_NOTE_MARK)
        i = j + 1
    return '\n'.join(out), store


def _strip_noncounting(text: str) -> str:
    """Strip elements that never count as words (code, math, links, etc).
    Preserves draftnotes and keepnotes so they can be isolated later.

    Assumes _extract_fences() has already run, so no fenced blocks remain."""

    # 2. Hide inline draftnotes before stripping ordinary inline code.  This
    # keeps adjacent note spans from being cross-paired by the code matcher.
    hidden_notes: List[str] = []

    def _hide_note(match):
        index = len(hidden_notes)
        hidden_notes.append(match.group(0))
        return f'{_HIDE_OPEN}{index}{_HIDE_CLOSE}'

    text = _INLINE_NOTE_RE.sub(_hide_note, text)
    text = re.sub(r'`(?:(?!\n\n)[^`])+`', '', text)

    for index, note in enumerate(hidden_notes):
        text = text.replace(f'{_HIDE_OPEN}{index}{_HIDE_CLOSE}', note)

    # 3. Strip HTML comments
    text = re.sub(r'<!--[\s\S]*?-->', '', text)
    # 4. Strip LaTeX math
    text = re.sub(r'\$\$[\s\S]*?\$\$', '', text)
    text = re.sub(r'\$[^$]*?\$', '', text)
    # 5. Handle markdown images: ![alt](url) -> "" 
    text = re.sub(r'!\[[^\]]*\]\([^\)]+\)', '', text)
    # 6. Handle markdown links: [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    # 7. Handle wikilinks: [[url|text]] -> text, [[text]] -> text
    text = re.sub(r'\[\[(?:[^\]|]+\|)?([^\]]+)\]\]', r'\1', text)
    return text


def _strip_reference_markers(text: str) -> str:
    """Remove named-footnote bookkeeping markers from prose buckets."""
    return _REFERENCE_MARKER_RE.sub('', text)


def _bucket_wc(text: str) -> int:
    """Count bucket prose without reference labels or reference markers."""
    return _wc(_strip_reference_markers(text))


def _clean_fenced_note_body(text: str) -> str:
    """Apply ordinary non-counting cleanup inside a fenced note body."""
    text, nested_fences = _extract_fences(text)
    text = _strip_noncounting(text).replace(_NOTE_MARK, '')

    # Nested note syntax remains part of the outer note's prose bucket, but its
    # bookkeeping words and markers do not.
    text = RE_DIV_DRAFTNOTE.sub(r'\1', text)
    text = RE_DIV_KEEPNOTE.sub(r'\1', text)
    text = _INLINE_NOTE_CAP.sub(r'\1', text)
    text, inline_notes = _extract_inline_notes(text)

    parts = [text, *inline_notes]
    parts.extend(_clean_fenced_note_body(body) for _, body in nested_fences)
    return _strip_reference_markers('\n'.join(parts))


def _extract_reference_footnotes(text: str) -> Tuple[str, List[str]]:
    """Remove Pandoc named-footnote definitions and return their prose bodies.

    Continuation blocks require a tab or at least four leading spaces. Blank
    lines belong to a definition only when followed by such a continuation.
    """
    lines = text.splitlines(keepends=True)
    output: List[str] = []
    bodies: List[str] = []
    i = 0

    while i < len(lines):
        bare = lines[i].rstrip('\r\n')
        start = _REF_FOOTNOTE_START_RE.match(bare)
        if not start:
            output.append(lines[i])
            i += 1
            continue

        body_parts = [start.group(2)]
        j = i + 1
        block_continuation = False
        while j < len(lines):
            candidate = lines[j].rstrip('\r\n')
            continuation_re = (
                _FOOTNOTE_BLOCK_CONTINUATION_RE
                if block_continuation
                else _FOOTNOTE_IMMEDIATE_CONTINUATION_RE
            )
            continuation = continuation_re.match(candidate)
            if continuation:
                body_parts.append(continuation.group(1))
                j += 1
                continue

            if candidate.strip() == '':
                next_content = j
                while (
                    next_content < len(lines)
                    and lines[next_content].rstrip('\r\n').strip() == ''
                ):
                    next_content += 1
                if (
                    next_content < len(lines)
                    and _FOOTNOTE_BLOCK_CONTINUATION_RE.match(
                        lines[next_content].rstrip('\r\n')
                    )
                ):
                    body_parts.extend('' for _ in range(j, next_content))
                    j = next_content
                    block_continuation = True
                    continue
            break

        bodies.append('\n'.join(body_parts))
        # Preserve line boundaries so removing a definition cannot join prose
        # tokens that appeared on the surrounding lines.
        output.extend(
            ''.join(char for char in line if char in '\r\n')
            for line in lines[i:j]
        )
        i = j

    return ''.join(output), bodies

def compute_breakdown(text: str) -> Dict[str, int]:
    """Break the document down into disjoint word-count buckets.
    Extraction order guarantees sections don't double-count."""
    text = strip_frontmatter(text)
    text = _HEADING_COUNT_RE.sub(r'\1', text)
    text, fenced_notes = _extract_fences(text)
    text = _strip_noncounting(text)

    # 1. Extract Draftnotes (fenced ones were pulled out above).
    draft_count = sum(
        _wc(_clean_fenced_note_body(body))
        for kind, body in fenced_notes
        if kind == 'draftnote'
    )
    keep_count = sum(
        _wc(_clean_fenced_note_body(body))
        for kind, body in fenced_notes
        if kind == 'keepnote'
    )
    text = text.replace(_NOTE_MARK, '')

    def _take_draft(m):
        nonlocal draft_count
        draft_count += _bucket_wc(m.group(1))
        return ''
    text = RE_DIV_DRAFTNOTE.sub(_take_draft, text)
    text = _INLINE_NOTE_CAP.sub(_take_draft, text)

    # 2. Extract Keepnotes
    def _take_keep(m):
        nonlocal keep_count
        keep_count += _bucket_wc(m.group(1))
        return ''
    text = RE_DIV_KEEPNOTE.sub(_take_keep, text)

    # 3. Extract Inline Footnotes before reference definitions. This prevents a
    # literal `[^id]:` line inside a balanced ^[...] comment from being promoted
    # to a real named footnote. Inline notes nested in genuine definitions are
    # removed here too and remain in their own disjoint bucket.
    text, inline_notes = _extract_inline_notes(text)
    inline_count = sum(_bucket_wc(note) for note in inline_notes)

    # 4. Extract Proper Footnotes (Reference style)
    proper_count = 0
    text, proper_footnotes = _extract_reference_footnotes(text)
    for body in proper_footnotes:
        proper_count += _bucket_wc(body)

    # 5. Drop in-text footnote reference markers [^id]
    text = _strip_reference_markers(text)

    # 6. Remaining is body prose
    body_count = _wc(text)

    return {
        'body': body_count,
        'proper_footnotes': proper_count,
        'inline_footnotes': inline_count,
        'draftnotes': draft_count,
        'keepnotes': keep_count
    }


def count_words(text: str) -> Tuple[int, int]:
    """Return (primary_count, all_prose_count), excluding markup markers."""
    breakdown = compute_breakdown(text)
    filtered = breakdown['body'] + breakdown['proper_footnotes']
    unfiltered = sum(breakdown.values())
    return filtered, unfiltered


# =============================================================================
# AST & SECTION PARSING
# =============================================================================


def _mask_range(characters: List[str], start: int, end: int) -> None:
    """Blank a source span while preserving its line separators."""
    for index in range(start, end):
        if characters[index] not in '\r\n':
            characters[index] = ' '


def _mask_fenced_regions(text: str, characters: List[str]) -> None:
    """Mask balanced fenced blocks without changing source line positions."""
    lines = text.splitlines(keepends=True)
    offsets: List[int] = []
    offset = 0
    for line in lines:
        offsets.append(offset)
        offset += len(line)

    i = 0
    while i < len(lines):
        opening = _FENCE_OPEN_RE.match(lines[i].rstrip('\r\n'))
        if not opening:
            i += 1
            continue

        ticks = opening.group(1)
        j = i + 1
        while j < len(lines):
            closing = _FENCE_CLOSE_RE.match(lines[j].rstrip('\r\n'))
            if (
                closing
                and closing.group(1)[0] == ticks[0]
                and len(closing.group(1)) >= len(ticks)
            ):
                break
            j += 1

        if j >= len(lines):
            i += 1
            continue
        _mask_range(characters, offsets[i], offsets[j] + len(lines[j]))
        i = j + 1


def _matching_code_span_end(text: str, start: int) -> int | None:
    """Find the closing backtick run for a code span at start."""
    run_end = start
    while run_end < len(text) and text[run_end] == '`':
        run_end += 1
    delimiter = text[start:run_end]
    search_from = run_end

    while True:
        closing = text.find(delimiter, search_from)
        if closing < 0:
            return None
        closing_end = closing + len(delimiter)
        if (
            (closing == 0 or text[closing - 1] != '`')
            and (closing_end == len(text) or text[closing_end] != '`')
        ):
            if _BLANK_PARAGRAPH_RE.search(text, run_end, closing):
                return None
            return closing_end
        search_from = closing + 1


def _mask_code_and_html(text: str, characters: List[str]) -> None:
    """Mask code spans and HTML comments in left-to-right source order."""
    visible = ''.join(characters)
    cursor = 0
    while cursor < len(visible):
        code_start = visible.find('`', cursor)
        comment_start = visible.find('<!--', cursor)
        candidates = [p for p in (code_start, comment_start) if p >= 0]
        if not candidates:
            return

        start = min(candidates)
        if start == comment_start:
            closing = visible.find('-->', start + 4)
            if closing < 0:
                cursor = start + 4
                continue
            end = closing + 3
        else:
            end = _matching_code_span_end(visible, start)
            if end is None:
                cursor = start + 1
                continue

        _mask_range(characters, start, end)
        cursor = end


def _mask_regex_regions(characters: List[str], pattern: re.Pattern) -> None:
    """Mask every non-overlapping match in the currently visible text."""
    visible = ''.join(characters)
    for match in pattern.finditer(visible):
        _mask_range(characters, match.start(), match.end())


def _mask_inline_notes(characters: List[str]) -> None:
    """Mask balanced ^[...] notes using the counting scanner's rules."""
    visible = ''.join(characters)
    cursor = 0
    while cursor < len(visible):
        start = visible.find('^[', cursor)
        if start < 0:
            return

        depth = 1
        position = start + 2
        while (
            position < len(visible)
            and not _BLANK_PARAGRAPH_RE.match(visible, position)
        ):
            if (
                visible[position] == '\\'
                and position + 1 < len(visible)
                and visible[position + 1] in '[]\\'
            ):
                position += 2
                continue
            if visible[position] == '[':
                depth += 1
            elif visible[position] == ']':
                depth -= 1
                if depth == 0:
                    _mask_range(characters, start, position + 1)
                    cursor = position + 1
                    break
            position += 1
        else:
            cursor = start + 2


def _mask_toc_hidden_regions(text: str) -> str:
    """Hide syntax whose contents cannot introduce document sections."""
    characters = list(text)
    _mask_fenced_regions(text, characters)
    _mask_regex_regions(characters, RE_DIV_DRAFTNOTE)
    _mask_regex_regions(characters, RE_DIV_KEEPNOTE)
    _mask_code_and_html(text, characters)
    _mask_regex_regions(characters, re.compile(r'\$\$[\s\S]*?\$\$'))
    _mask_regex_regions(characters, re.compile(r'\$[^$]*?\$'))
    _mask_inline_notes(characters)
    return ''.join(characters)


@dataclass(frozen=True)
class ProseSpan:
    """A source-offset range assigned to one attribution reporting bucket."""

    start: int
    end: int
    bucket: str


def _assign_bucket(
    buckets: List[str], start: int, end: int, bucket: str
) -> None:
    start = max(0, start)
    end = min(len(buckets), end)
    if start >= end:
        return
    buckets[start:end] = [bucket] * (end - start)


def _inline_footnote_regions(text: str) -> List[Tuple[int, int, int, int]]:
    """Return (outer-start, outer-end, body-start, body-end) ranges."""
    regions: List[Tuple[int, int, int, int]] = []
    cursor = 0
    while cursor < len(text):
        start = text.find('^[', cursor)
        if start < 0:
            break
        body_start = start + 2
        depth = 1
        position = body_start
        while position < len(text) and not _BLANK_PARAGRAPH_RE.match(
            text, position
        ):
            if (
                text[position] == '\\'
                and position + 1 < len(text)
                and text[position + 1] in '[]\\'
            ):
                position += 2
                continue
            if text[position] == '[':
                depth += 1
            elif text[position] == ']':
                depth -= 1
                if depth == 0:
                    regions.append((start, position + 1, body_start, position))
                    cursor = position + 1
                    break
            position += 1
        else:
            cursor = start + 2
    return regions


def _fenced_regions(text: str) -> List[Tuple[int, int, int, int, str]]:
    """Return offset ranges for complete CommonMark-style fenced blocks."""
    lines = text.splitlines(keepends=True)
    offsets: List[int] = []
    offset = 0
    for line in lines:
        offsets.append(offset)
        offset += len(line)

    regions: List[Tuple[int, int, int, int, str]] = []
    index = 0
    while index < len(lines):
        opening = _FENCE_OPEN_RE.match(lines[index].rstrip('\r\n'))
        if not opening:
            index += 1
            continue
        fence = opening.group(1)
        closing_index = index + 1
        while closing_index < len(lines):
            closing = _FENCE_CLOSE_RE.match(
                lines[closing_index].rstrip('\r\n')
            )
            if (
                closing
                and closing.group(1)[0] == fence[0]
                and len(closing.group(1)) >= len(fence)
            ):
                break
            closing_index += 1
        if closing_index >= len(lines):
            index += 1
            continue

        info = opening.group(2).strip()
        language = info.split(None, 1)[0].lower() if info else ''
        outer_start = offsets[index]
        body_start = outer_start + len(lines[index])
        body_end = offsets[closing_index]
        outer_end = body_end + len(lines[closing_index])
        regions.append(
            (outer_start, outer_end, body_start, body_end, language)
        )
        index = closing_index + 1
    return regions


def _reference_footnote_regions(
    text: str,
) -> List[Tuple[int, int, int, int]]:
    """Return offset ranges using DraftDown's continuation-line rules."""
    lines = text.splitlines(keepends=True)
    offsets: List[int] = []
    offset = 0
    for line in lines:
        offsets.append(offset)
        offset += len(line)

    regions: List[Tuple[int, int, int, int]] = []
    index = 0
    while index < len(lines):
        bare = lines[index].rstrip('\r\n')
        opening = _REF_FOOTNOTE_START_RE.match(bare)
        if not opening:
            index += 1
            continue

        body_start = offsets[index] + opening.start(2)
        end_index = index + 1
        block_continuation = False
        while end_index < len(lines):
            candidate = lines[end_index].rstrip('\r\n')
            continuation_re = (
                _FOOTNOTE_BLOCK_CONTINUATION_RE
                if block_continuation
                else _FOOTNOTE_IMMEDIATE_CONTINUATION_RE
            )
            if continuation_re.match(candidate):
                end_index += 1
                continue
            if candidate.strip() == '':
                next_content = end_index
                while (
                    next_content < len(lines)
                    and lines[next_content].rstrip('\r\n').strip() == ''
                ):
                    next_content += 1
                if (
                    next_content < len(lines)
                    and _FOOTNOTE_BLOCK_CONTINUATION_RE.match(
                        lines[next_content].rstrip('\r\n')
                    )
                ):
                    end_index = next_content
                    block_continuation = True
                    continue
            break

        outer_end = offsets[end_index] if end_index < len(lines) else len(text)
        regions.append((offsets[index], outer_end, body_start, outer_end))
        index = end_index
    return regions


_HTML_COMMENT_RE = re.compile(r'<!--[\s\S]*?-->')
_DISPLAY_MATH_RE = re.compile(r'\$\$[\s\S]*?\$\$')
_INLINE_MATH_RE = re.compile(r'\$[^$]*?\$')
_LINK_DESTINATION_RE = re.compile(r'\]\(([^)\n]*)\)')
_IMAGE_RE = re.compile(r'!\[[^\]]*\]\([^)\n]+\)')
_REFERENCE_MARKER_SPAN_RE = re.compile(r'\[\^[^\]]+\]')
_HEADING_COUNT_ANNOTATION_RE = re.compile(
    r'(?m)^#+\s+.*?(\s+\[\d+(?:/\d+)?\])[ \t\r]*$'
)


def _masked_for_regions(
    text: str, regions: List[Tuple[int, int]]
) -> str:
    characters = list(text)
    for start, end in regions:
        _mask_range(characters, start, end)
    return ''.join(characters)


def _code_span_regions(text: str) -> List[Tuple[int, int]]:
    """Return balanced backtick spans using DraftDown's delimiter scanner."""
    regions: List[Tuple[int, int]] = []
    cursor = 0
    while cursor < len(text):
        start = text.find('`', cursor)
        if start < 0:
            break
        end = _matching_code_span_end(text, start)
        if end is None:
            cursor = start + 1
            continue
        regions.append((start, end))
        cursor = end
    return regions


def _inline_code_regions(
    text: str,
    fenced: List[Tuple[int, int, int, int, str]],
    inline_notes: List[Tuple[int, int, int, int]],
) -> List[Tuple[int, int]]:
    """Find ordinary code spans without pairing note or fence delimiters."""
    protected = [(start, end) for start, end, _, _, _ in fenced]
    protected.extend((start, end) for start, end, _, _ in inline_notes)
    visible = _masked_for_regions(text, protected)
    regions = _code_span_regions(visible)

    containers = [
        (body_start, body_end)
        for _, _, body_start, body_end, language in fenced
        if language in ('draftnote', 'keepnote')
    ]
    containers.extend(
        (body_start, body_end)
        for _, _, body_start, body_end in inline_notes
    )
    for body_start, body_end in containers:
        body = text[body_start:body_end]
        nested = [
            (start - body_start, end - body_start)
            for start, end, _, _ in inline_notes
            if body_start <= start and end <= body_end
        ]
        visible_body = _masked_for_regions(body, nested)
        regions.extend(
            (body_start + start, body_start + end)
            for start, end in _code_span_regions(visible_body)
        )
    return regions


def classify_prose_spans(text: str) -> Tuple[ProseSpan, ...]:
    """Classify every source character for attribution without changing bytes."""
    if not text:
        return ()
    buckets = ['body'] * len(text)

    fenced = _fenced_regions(text)
    inline_draftnotes = [
        (*match.span(), *match.span(1)) for match in _INLINE_NOTE_CAP.finditer(text)
    ]
    code_spans = _inline_code_regions(text, fenced, inline_draftnotes)
    hidden_from_inline_notes = [
        (start, end) for start, end, _, _, _ in fenced
    ]
    hidden_from_inline_notes.extend(
        (start, end) for start, end, _, _ in inline_draftnotes
    )
    hidden_from_inline_notes.extend(code_spans)
    for pattern in (
        _HTML_COMMENT_RE,
        _DISPLAY_MATH_RE,
        _INLINE_MATH_RE,
        _IMAGE_RE,
    ):
        hidden_from_inline_notes.extend(
            match.span() for match in pattern.finditer(text)
        )
    inline_footnotes = _inline_footnote_regions(
        _masked_for_regions(text, hidden_from_inline_notes)
    )
    reference_footnotes = _reference_footnote_regions(text)

    # Broad syntax and non-prose regions are apparatus. Note prose is restored
    # below, before nested code/math is marked as apparatus one final time.
    lines = text.splitlines(keepends=True)
    frontmatter_end = 0
    if lines and lines[0].rstrip(' \t\r\n') == '---':
        offset = len(lines[0])
        for line in lines[1:]:
            offset += len(line)
            if line.rstrip(' \t\r\n') in ('---', '...'):
                frontmatter_end = offset
                _assign_bucket(buckets, 0, offset, 'apparatus')
                break

    for start, end, _, _, _ in fenced:
        _assign_bucket(buckets, start, end, 'apparatus')
    for start, end, _, _ in reference_footnotes:
        _assign_bucket(buckets, start, end, 'apparatus')
    for start, end, _, _ in (*inline_footnotes, *inline_draftnotes):
        _assign_bucket(buckets, start, end, 'apparatus')
    for pattern in (
        _HTML_COMMENT_RE,
        _DISPLAY_MATH_RE,
        _INLINE_MATH_RE,
        _IMAGE_RE,
    ):
        for match in pattern.finditer(text):
            _assign_bucket(buckets, *match.span(), 'apparatus')
    for match in _LINK_DESTINATION_RE.finditer(text):
        _assign_bucket(buckets, *match.span(1), 'apparatus')
    for match in _HEADING_COUNT_ANNOTATION_RE.finditer(text):
        _assign_bucket(buckets, *match.span(1), 'apparatus')

    # Restore note bodies from least to most dominant nesting semantics.
    for _, _, body_start, body_end in reference_footnotes:
        _assign_bucket(buckets, body_start, body_end, 'proper_footnote')
    for _, _, body_start, body_end in inline_footnotes:
        _assign_bucket(buckets, body_start, body_end, 'inline_footnote')
    for _, _, body_start, body_end in inline_draftnotes:
        _assign_bucket(buckets, body_start, body_end, 'draftnote')
    for match in RE_DIV_DRAFTNOTE.finditer(text):
        _assign_bucket(buckets, *match.span(), 'apparatus')
        _assign_bucket(buckets, *match.span(1), 'draftnote')
    for match in RE_DIV_KEEPNOTE.finditer(text):
        _assign_bucket(buckets, *match.span(), 'apparatus')
        _assign_bucket(buckets, *match.span(1), 'keepnote')
    for _, _, body_start, body_end, language in fenced:
        if language in ('draftnote', 'keepnote'):
            _assign_bucket(buckets, body_start, body_end, language)
    for outer_start, outer_end, _, _, language in fenced:
        if language not in ('draftnote', 'keepnote'):
            _assign_bucket(buckets, outer_start, outer_end, 'apparatus')

    # Nested non-prose always wins over restored note prose.
    for pattern in (
        _HTML_COMMENT_RE,
        _DISPLAY_MATH_RE,
        _INLINE_MATH_RE,
        _IMAGE_RE,
        _REFERENCE_MARKER_SPAN_RE,
    ):
        for match in pattern.finditer(text):
            _assign_bucket(buckets, *match.span(), 'apparatus')
    for match in _LINK_DESTINATION_RE.finditer(text):
        _assign_bucket(buckets, *match.span(1), 'apparatus')
    for start, end in code_spans:
        _assign_bucket(buckets, start, end, 'apparatus')
    if frontmatter_end:
        _assign_bucket(buckets, 0, frontmatter_end, 'apparatus')

    spans: List[ProseSpan] = []
    start = 0
    bucket = buckets[0]
    for index, current in enumerate(buckets[1:], start=1):
        if current != bucket:
            spans.append(ProseSpan(start, index, bucket))
            start, bucket = index, current
    spans.append(ProseSpan(start, len(text), bucket))
    return tuple(spans)


@dataclass
class Section:
    level: int
    title: str
    content_lines: List[str] = field(default_factory=list)
    children: List['Section'] = field(default_factory=list)
    source_text: str | None = field(default=None, repr=False, compare=False)
    
    @property
    def own_word_count(self) -> int:
        """Count words in this section's body and proper footnotes only."""
        filtered, _ = count_words("\n".join(self.content_lines))
        heading_words = _wc(self.title) if self.level > 0 else 0
        return filtered + heading_words

    @property
    def own_unfiltered_word_count(self) -> int:
        """Count all prose in this section, including its heading and notes."""
        _, unfiltered = count_words("\n".join(self.content_lines))
        heading_words = _wc(self.title) if self.level > 0 else 0
        return unfiltered + heading_words

    @property
    def total_word_count(self) -> int:
        """Count words in this section and all children (body + proper footnotes)."""
        if self.level == 0 and self.source_text is not None:
            return count_words(self.source_text)[0]
        return self.own_word_count + sum(c.total_word_count for c in self.children)

    @property
    def total_unfiltered_word_count(self) -> int:
        """Count ALL words (including draftnotes, keepnotes, inline footnotes)."""
        if self.level == 0 and self.source_text is not None:
            return count_words(self.source_text)[1]
        return self.own_unfiltered_word_count + sum(
            c.total_unfiltered_word_count for c in self.children
        )

def parse_markdown(text: str) -> Section:
    """Parse a Markdown document into a hierarchical Section tree."""
    source_text = text
    text = strip_frontmatter(text)
    lines = text.split("\n")
    visible_lines = _mask_toc_hidden_regions(text).split("\n")
    
    root = Section(level=0, title="Root", source_text=source_text)
    stack = [root]
    
    for line, heading_line in zip(lines, visible_lines):
        match = RE_HEADING.match(heading_line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            new_section = Section(level=level, title=title)
            
            while stack and stack[-1].level >= level:
                stack.pop()
            
            stack[-1].children.append(new_section)
            stack.append(new_section)
        else:
            stack[-1].content_lines.append(line)
            
    return root
