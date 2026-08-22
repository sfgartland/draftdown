"""DraftDown source-to-source rewrites.

Frontmatter stripping, CriticMarkup resolution, and the Pandoc pre-pass that
turns dialect syntax into native Pandoc Divs and Spans for the Lua filter to
style.
"""

import re
from typing import List, Tuple

from draftdown.dialect import (
    RE_CRITIC_ADD, RE_CRITIC_COM, RE_CRITIC_DEL, RE_CRITIC_HL, RE_CRITIC_SUB,
    RE_FENCED_DRAFTNOTE, RE_FENCED_KEEPNOTE, RE_INLINE_DRAFTNOTE,
    _BLANK_PARAGRAPH_RE,
)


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

