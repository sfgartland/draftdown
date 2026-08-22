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

from draftdown.dialect import *  # noqa: F401,F403
from draftdown.dialect import (  # noqa: F401
    _BLANK_PARAGRAPH_RE, _DISPLAY_MATH_RE, _FENCE_CLOSE_RE, _FENCE_OPEN_RE,
    _FOOTNOTE_BLOCK_CONTINUATION_RE, _FOOTNOTE_IMMEDIATE_CONTINUATION_RE,
    _HEADING_COUNT_ANNOTATION_RE, _HEADING_COUNT_RE, _HIDE_CLOSE, _HIDE_OPEN,
    _HTML_COMMENT_RE, _IMAGE_RE, _INLINE_MATH_RE, _INLINE_NOTE_BODY,
    _INLINE_NOTE_CAP, _INLINE_NOTE_RE, _LINK_DESTINATION_RE, _NOTE_MARK,
    _REF_FOOTNOTE_START_RE, _REFERENCE_MARKER_RE, _REFERENCE_MARKER_SPAN_RE,
    _WORD_RE,
)
from draftdown.transform import (  # noqa: F401
    _extract_inline_notes, prepare_for_pandoc, strip_frontmatter,
    strip_inline_footnotes, transform_criticmarkup,
)
from draftdown.counting import (  # noqa: F401
    _bucket_wc, _clean_fenced_note_body, _extract_fences,
    _extract_reference_footnotes, _strip_noncounting,
    _strip_reference_markers, _wc, compute_breakdown, count_words,
)
from draftdown.spans import (  # noqa: F401
    ProseSpan, SPAN_BUCKETS, _assign_bucket, _code_span_regions,
    _fenced_regions, _inline_code_regions, _inline_footnote_regions,
    _mask_code_and_html, _mask_fenced_regions, _mask_inline_notes,
    _mask_range, _mask_regex_regions, _mask_toc_hidden_regions,
    _masked_for_regions, _matching_code_span_end,
    _reference_footnote_regions, classify_prose_spans, fenced_regions,
)

# =============================================================================
# REGEX CONSTANTS
# =============================================================================



# =============================================================================
# TRANSFORMERS & STRIPPERS
# =============================================================================


# =============================================================================
# WORD COUNTING ENGINE
# =============================================================================




# =============================================================================
# AST & SECTION PARSING
# =============================================================================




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
