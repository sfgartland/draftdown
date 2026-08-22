"""DraftDown syntax: every regex constant that defines the dialect.

No logic lives here. Every other module reads its patterns from this one,
which is what makes a configurable dialect a non-breaking addition later
(see the 2026-08-22 package design, section 10).
"""

import re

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

_WORD_RE = re.compile(r"\w+(?:['’/\-‐‑]\w+)*")

# Private-use sentinel: never occurs in prose, never matches \w, so it is
# invisible to _wc() and safe to leave in the text between passes.
_NOTE_MARK = '\uE000'
_HIDE_OPEN = '\uE001'
_HIDE_CLOSE = '\uE002'

_FENCE_OPEN_RE = re.compile(r'^[ \t]*(`{3,}|~{3,})[ \t]*(.*?)[ \t\r]*$')
_FENCE_CLOSE_RE = re.compile(r'^\s*(`{3,}|~{3,})[ \t\r]*$')

_HTML_COMMENT_RE = re.compile(r'<!--[\s\S]*?-->')
_DISPLAY_MATH_RE = re.compile(r'\$\$[\s\S]*?\$\$')
_INLINE_MATH_RE = re.compile(r'\$[^$]*?\$')
_LINK_DESTINATION_RE = re.compile(r'\]\(([^)\n]*)\)')
_IMAGE_RE = re.compile(r'!\[[^\]]*\]\([^)\n]+\)')
_REFERENCE_MARKER_SPAN_RE = re.compile(r'\[\^[^\]]+\]')
_HEADING_COUNT_ANNOTATION_RE = re.compile(
    r'(?m)^#+\s+.*?(\s+\[\d+(?:/\d+)?\])[ \t\r]*$'
)


# Public promotion of the word tokenizer. Downstream analysis tools embed
# WORD_RE.pattern in their own regexes, so this is API, not an internal.
WORD_RE = _WORD_RE

# Public names for the masking sentinels. These are Unicode Private Use Area
# characters -- referenced by escape, never by glyph.
NOTE_MARK = _NOTE_MARK
HIDE_OPEN = _HIDE_OPEN
HIDE_CLOSE = _HIDE_CLOSE
