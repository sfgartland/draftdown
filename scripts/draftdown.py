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
from typing import List, Tuple, Optional, Dict, Iterator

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

# Headings
RE_HEADING = re.compile(r"^(#+)\s+(.*?)(?:\s*\[\d+(?:/\d+)?\])?$")


# =============================================================================
# TRANSFORMERS & STRIPPERS
# =============================================================================

def strip_frontmatter(text: str) -> str:
    """Strip YAML frontmatter from the document."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return text
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            # Replace frontmatter with blank lines to preserve line numbers
            return "\n" * i + "\n".join(lines[i + 1:])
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

def strip_inline_footnotes(content: str) -> str:
    """Remove ^[...] inline footnotes, correctly handling nested brackets."""
    result = []
    i = 0
    n = len(content)
    while i < n:
        if content[i:i+2] == '^[':
            depth = 0
            j = i + 1
            matched = False
            while j < n:
                if content[j] == '[':
                    depth += 1
                elif content[j] == ']':
                    depth -= 1
                    if depth == 0:
                        j += 1
                        matched = True
                        break
                elif content[j:j+2] == '\n\n':
                    break # Unclosed bracket safeguard
                j += 1
            
            if matched:
                i = j
            else:
                result.append(content[i])
                i += 1
        else:
            result.append(content[i])
            i += 1
    return ''.join(result)


# =============================================================================
# WORD COUNTING ENGINE
# =============================================================================

def _wc(text: str) -> int:
    """Raw word count utility."""
    return len(re.findall(r'\w+', text))

def _strip_noncounting(text: str) -> str:
    """Strip elements that never count as words (code, math, links, etc).
    Preserves draftnotes and keepnotes so they can be isolated later."""
    
    # 1. Strip fenced code blocks that are NOT draftnote/keepnote
    def repl_fenced(m):
        lang = m.group(1).strip()
        if lang in ('draftnote', 'keepnote'):
            return m.group(0)
        return ''
    text = RE_FENCED_BLOCK.sub(repl_fenced, text)
    
    # 2. Strip inline code that is NOT an inline draftnote
    def repl_inline(m):
        content = m.group(1)
        if content.startswith('draftnote ') or content.startswith('? '):
            return m.group(0)
        return ''
    text = re.sub(r'(?<!`)`((?:(?!\n\n)[^`])+)`(?!`)', repl_inline, text)
    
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

def compute_breakdown(text: str) -> Dict[str, int]:
    """Break the document down into disjoint word-count buckets.
    Extraction order guarantees sections don't double-count."""
    text = _strip_noncounting(text)

    # 1. Extract Draftnotes
    draft_count = 0
    def _take_draft(m):
        nonlocal draft_count
        draft_count += _wc(m.group(1))
        return ''
    text = RE_DIV_DRAFTNOTE.sub(_take_draft, text)
    text = RE_FENCED_DRAFTNOTE.sub(_take_draft, text)
    text = RE_INLINE_DRAFTNOTE.sub(_take_draft, text)

    # 2. Extract Keepnotes
    keep_count = 0
    def _take_keep(m):
        nonlocal keep_count
        keep_count += _wc(m.group(1))
        return ''
    text = RE_DIV_KEEPNOTE.sub(_take_keep, text)
    text = RE_FENCED_KEEPNOTE.sub(_take_keep, text)

    # 3. Extract Proper Footnotes (Reference style)
    proper_count = 0
    def _take_footnote(m):
        nonlocal proper_count
        # The footnote body might contain inline footnotes, those count towards proper
        body = m.group(1)
        # Strip inline footnote markers from the body to avoid double counting if we counted them
        # However, they belong to the proper footnote's count.
        proper_count += _wc(body)
        return ''
    text = RE_REF_FOOTNOTE_DEF.sub(_take_footnote, text)

    # 4. Extract remaining Inline Footnotes
    inline_count = 0
    def _take_inline(m):
        nonlocal inline_count
        inline_count += _wc(m.group(1))
        return ''
    text = RE_INLINE_FOOTNOTE.sub(_take_inline, text)

    # 5. Drop in-text footnote reference markers [^id]
    text = re.sub(r'\[\^[^\]]+\]', '', text)

    # 6. Remaining is body prose
    body_count = _wc(text)

    return {
        'body': body_count,
        'proper_footnotes': proper_count,
        'inline_footnotes': inline_count,
        'draftnotes': draft_count,
        'keepnotes': keep_count
    }


# =============================================================================
# AST & SECTION PARSING
# =============================================================================

@dataclass
class Section:
    level: int
    title: str
    content_lines: List[str] = field(default_factory=list)
    children: List['Section'] = field(default_factory=list)
    
    @property
    def own_word_count(self) -> int:
        """Count words in this section's body and proper footnotes only."""
        text = "\n".join(self.content_lines)
        bd = compute_breakdown(text)
        return bd['body'] + bd['proper_footnotes']

    @property
    def total_word_count(self) -> int:
        """Count words in this section and all children (body + proper footnotes)."""
        return self.own_word_count + sum(c.total_word_count for c in self.children)

    @property
    def total_unfiltered_word_count(self) -> int:
        """Count ALL words (including draftnotes, keepnotes, inline footnotes)."""
        text = "\n".join(self.content_lines)
        bd = compute_breakdown(text)
        own_unfiltered = sum(bd.values())
        return own_unfiltered + sum(c.total_unfiltered_word_count for c in self.children)

def parse_markdown(text: str) -> Section:
    """Parse a Markdown document into a hierarchical Section tree."""
    text = strip_frontmatter(text)
    lines = text.split("\n")
    
    root = Section(level=0, title="Root")
    stack = [root]
    
    for line in lines:
        match = RE_HEADING.match(line)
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
