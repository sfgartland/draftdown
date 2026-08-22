"""DraftDown word counting.

Breaks a document into disjoint buckets -- body prose, named footnotes,
inline footnotes, draftnotes, keepnotes -- so a caller can total whichever
of them its word band actually counts.
"""

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from draftdown.dialect import (
    RE_DIV_DRAFTNOTE, RE_DIV_KEEPNOTE, WORD_RE,
    _FENCE_CLOSE_RE, _FENCE_OPEN_RE,
    _FOOTNOTE_BLOCK_CONTINUATION_RE, _FOOTNOTE_IMMEDIATE_CONTINUATION_RE,
    _HEADING_COUNT_RE, _HIDE_CLOSE, _HIDE_OPEN, _INLINE_NOTE_CAP,
    _INLINE_NOTE_RE,
    _NOTE_MARK, _REF_FOOTNOTE_START_RE, _REFERENCE_MARKER_RE,
)
from draftdown.transform import _extract_inline_notes, strip_frontmatter


def _wc(text: str) -> int:
    """Count Unicode word tokens, preserving approved internal connectors."""
    return len(WORD_RE.findall(text))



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



# The counting vocabulary: the keys compute_breakdown returns. Plural by
# history. Distinct from spans.SPAN_BUCKETS, which is singular and carries
# an extra 'apparatus' member. The two are deliberately not unified --
# the singular names are load-bearing for downstream attribution tools.
COUNT_BUCKETS: frozenset = frozenset(
    ("body", "proper_footnotes", "inline_footnotes", "draftnotes", "keepnotes")
)


@dataclass(frozen=True)
class CountPolicy:
    """Which buckets total toward a word count.

    The default, JOURNAL, counts body prose and named footnotes -- the
    convention most word bands use. Journals that exclude footnotes want
    BODY_ONLY; EVERYTHING totals all prose including editorial notes.
    """

    counted: frozenset
    count_headings: bool = True

    def __post_init__(self) -> None:
        unknown = set(self.counted) - COUNT_BUCKETS
        if unknown:
            raise ValueError(
                f"unknown count bucket(s): {sorted(unknown)}. "
                f"Valid buckets are {sorted(COUNT_BUCKETS)}. "
                "Note that span buckets (singular, e.g. 'proper_footnote') "
                "belong to draftdown.spans and are not countable."
            )

    def total(self, breakdown: Dict[str, int]) -> int:
        """Sum the buckets this policy counts from a compute_breakdown result."""
        return sum(breakdown[name] for name in self.counted)


JOURNAL = CountPolicy(frozenset({"body", "proper_footnotes"}))
BODY_ONLY = CountPolicy(frozenset({"body"}))
EVERYTHING = CountPolicy(COUNT_BUCKETS)
