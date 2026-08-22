"""DraftDown documents: the section tree and the primary Document API."""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Dict, List, Optional, Tuple

from draftdown.counting import (
    JOURNAL, CountPolicy, _wc, compute_breakdown, count_words,
)
from draftdown.dialect import RE_HEADING
from draftdown.spans import ProseSpan, _mask_toc_hidden_regions, classify_prose_spans
from draftdown.transform import strip_frontmatter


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

    def count(
        self, policy: Optional[CountPolicy] = None, recursive: bool = False
    ) -> int:
        """Total this section under `policy`.

        `recursive=True` includes all descendant sections. The heading's own
        words count when policy.count_headings is set and this is not the
        synthetic root.
        """
        if policy is None:
            policy = JOURNAL
        own = policy.total(compute_breakdown("\n".join(self.content_lines)))
        if policy.count_headings and self.level > 0:
            own += _wc(self.title)
        if not recursive:
            return own
        return own + sum(
            child.count(policy, recursive=True) for child in self.children
        )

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


class Document:
    """A parsed DraftDown source.

    The primary entry point. Holds the source bytes unchanged and computes
    each derived view lazily, so a caller who only wants a word count never
    pays for span classification.
    """

    def __init__(self, text: str) -> None:
        self._text = text

    @property
    def text(self) -> str:
        """The original source, byte-identical."""
        return self._text

    @cached_property
    def body(self) -> str:
        """The source with any leading YAML frontmatter removed."""
        return strip_frontmatter(self._text)

    @cached_property
    def spans(self) -> Tuple[ProseSpan, ...]:
        """Offset-preserving classification of every source character."""
        return classify_prose_spans(self._text)

    @cached_property
    def breakdown(self) -> Dict[str, int]:
        """Disjoint word counts per COUNT_BUCKETS bucket."""
        return compute_breakdown(self._text)

    @cached_property
    def sections(self) -> Section:
        """The heading hierarchy as a Section tree."""
        return parse_markdown(self._text)

    def count(self, policy: Optional[CountPolicy] = None) -> int:
        """Total the buckets `policy` counts. Defaults to JOURNAL."""
        if policy is None:
            policy = JOURNAL
        return policy.total(self.breakdown)


def parse(text: str) -> Document:
    """Parse DraftDown source into a Document."""
    return Document(text)
