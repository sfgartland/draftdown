#!/usr/bin/env python3
import sys
import re
import os
from typing import Tuple

def _strip_noncounting(text: str) -> str:
    """Strip elements that never count as words (code, math, image/link syntax),
    EXCEPT draftnotes/keepnotes which we handle separately."""
    
    # 1. Strip fenced code blocks that are NOT draftnote/keepnote
    def repl_fenced(m):
        lang = m.group(1).strip()
        if lang in ('draftnote', 'keepnote'):
            return m.group(0)
        return ''
    text = re.sub(r'(?m)^```(.*)$\n([\s\S]*?)^```\s*$', repl_fenced, text)
    
    # 2. Strip inline code that is NOT an inline draftnote
    # Backticks must pair strictly left-to-right: with lookaround guards
    # (the previous version), two adjacent spans like `? a``? b` mispair and
    # real prose after them gets swallowed. Sequential non-overlapping
    # matching pairs them correctly.
    # We still prevent matching across paragraphs (\n\n) to avoid runaway matches on unbalanced backticks.
    def repl_inline(m):
        content = m.group(1)
        if content.startswith('draftnote ') or content.startswith('? '):
            return m.group(0)
        return ''
    text = re.sub(r'`((?:(?!\n\n)[^`])+)`', repl_inline, text)
    
    # 3. Strip HTML comments
    text = re.sub(r'<!--[\s\S]*?-->', '', text)
    # 4. Strip LaTeX math
    text = re.sub(r'\$\$[\s\S]*?\$\$', '', text)
    text = re.sub(r'\$[^$]*?\$', '', text)
    # 5. Handle markdown images: ![alt](url) -> "" (images count as 0 words)
    text = re.sub(r'!\[[^\]]*\]\([^\)]+\)', '', text)
    # 6. Handle markdown links: [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    # 7. Handle wikilinks: [[url|text]] -> text, [[text]] -> text
    text = re.sub(r'\[\[(?:[^\]|]+\|)?([^\]]+)\]\]', r'\1', text)
    return text

def _wc(text: str) -> int:
    return len(re.findall(r'\w+', text))

def count_words(text: str) -> Tuple[int, int]:
    """Word counter that ignores code blocks, HTML comments, and formatting markers.
    Returns (filtered_count, unfiltered_count)."""
    text = _strip_noncounting(text)

    # Unfiltered count: excludes code, math, HTML comments but includes draftnotes/footnotes
    unfiltered_count = _wc(text)

    # Strip ::: draftnote and ::: keepnote blocks (legacy)
    text = re.sub(r':::\s*draftnote[\s\S]*?:::', '', text)
    text = re.sub(r':::\s*keepnote[\s\S]*?:::', '', text)
    # Strip fenced draftnotes/keepnotes
    text = re.sub(r'```\s*draftnote[\s\S]*?```', '', text)
    text = re.sub(r'```\s*keepnote[\s\S]*?```', '', text)
    # Strip inline draftnotes
    text = re.sub(r'`(?:draftnote|\?)\s+[^`]*?`', '', text)
    # Strip pandoc inline footnotes: ^[something]
    text = re.sub(r'\^\[[\s\S]*?\]', '', text)

    # Filtered count: excludes draftnotes/keepnotes/inline footnotes
    filtered_count = _wc(text)

    return filtered_count, unfiltered_count

def compute_breakdown(text: str) -> dict:
    """Break the document down into disjoint word-count buckets:
    proper (reference-style) footnotes, inline (^[...]) footnotes, draftnotes,
    keepnotes, and remaining body text.

    Extraction order is disjoint: draftnotes/keepnotes are removed first, then
    proper footnote definitions (with any inline footnotes nested inside them
    counted toward the inline bucket), then any remaining inline footnotes.
    """
    text = _strip_noncounting(text)

    draft_count = 0
    # 1. Draftnote blocks (remove so their contents count once).
    def _take_draft(m):
        nonlocal draft_count
        draft_count += _wc(m.group(1))
        return ''
    text = re.sub(r':::\s*draftnote([\s\S]*?):::', _take_draft, text)
    text = re.sub(r'```\s*draftnote([\s\S]*?)```', _take_draft, text)
    # 1b. Inline draftnotes
    text = re.sub(r'`(?:draftnote|\?)\s+([^`]*?)`', _take_draft, text)

    keep_count = 0
    def _take_keep(m):
        nonlocal keep_count
        keep_count += _wc(m.group(1))
        return ''
    text = re.sub(r':::\s*keepnote([\s\S]*?):::', _take_keep, text)
    text = re.sub(r'```\s*keepnote([\s\S]*?)```', _take_keep, text)

    inline_count = 0
    def _take_inline(m):
        nonlocal inline_count
        inline_count += _wc(m.group(1))
        return ''

    # 2. Proper footnote definitions: a line starting with [^id]: ...
    #    Pull nested inline footnotes out first (they count as inline), then
    #    count the remaining definition text as proper footnote words.
    proper_count = 0
    def _take_footnote(m):
        nonlocal proper_count
        body = re.sub(r'\^\[([\s\S]*?)\]', _take_inline, m.group(1))
        proper_count += _wc(body)
        return ''
    text = re.sub(r'(?m)^\[\^[^\]]+\]:(.*)$', _take_footnote, text)

    # 3. Remaining inline footnotes in body text.
    text = re.sub(r'\^\[([\s\S]*?)\]', _take_inline, text)

    # 4. Drop in-text footnote reference markers ([^id]) so their identifier
    #    tokens don't inflate the body prose count.
    text = re.sub(r'\[\^[^\]]+\]', '', text)

    # 5. Whatever is left is body prose.
    body_count = _wc(text)

    return {
        'body': body_count,
        'proper_footnotes': proper_count,
        'inline_footnotes': inline_count,
        'draftnotes': draft_count,
        'keepnotes': keep_count,
    }

def strip_frontmatter(text):
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2]
    return text

class Section:
    def __init__(self, level, title):
        self.level = level
        self.title = title
        self.content_lines = []
        self.own_word_count = 0
        self.total_word_count = 0
        self.own_unfiltered_word_count = 0
        self.total_unfiltered_word_count = 0
        self.children = []

def parse_markdown(text):
    text = strip_frontmatter(text)
    lines = text.splitlines()
    
    # Regex to match headings and capture level, title, and existing count
    # Matches: # Title [10/20] or ## Subtitle [5]
    heading_re = re.compile(r"^(#+)\s+(.*?)(?:\s*\[\d+(?:/\d+)?\])?$")
    
    root = Section(0, "Root")
    stack = [root]
    
    prefix_content = []
    
    for line in lines:
        match = heading_re.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            
            new_section = Section(level, title)
            
            # Find parent: the last section in stack with level < current level
            while len(stack) > 1 and stack[-1].level >= level:
                stack.pop()
            
            stack[-1].children.append(new_section)
            stack.append(new_section)
        else:
            if len(stack) == 1:
                prefix_content.append(line)
            else:
                stack[-1].content_lines.append(line)
    
    # Word count for content before any heading
    root.own_word_count, root.own_unfiltered_word_count = count_words("\n".join(prefix_content))
    
    def calc_counts(section):
        # Only overwrite own_word_count if it's a real section (level > 0)
        # Root's own_word_count is already set to the prefix words.
        if section.level > 0:
            section.own_word_count, section.own_unfiltered_word_count = count_words("\n".join(section.content_lines))
        
        section.total_word_count = section.own_word_count
        section.total_unfiltered_word_count = section.own_unfiltered_word_count
        for child in section.children:
            child_tot, child_unfilt = calc_counts(child)
            section.total_word_count += child_tot
            section.total_unfiltered_word_count += child_unfilt
        return section.total_word_count, section.total_unfiltered_word_count

    calc_counts(root)
    return root

def print_toc(section):
    if section.level > 0:
        # Hierarchical TOC with wordcount per section
        # Format: (wordcount-for-current-section/total-count-of-this-section-and-subsections)
        indent = "  " * (section.level - 1)
        print(f"{indent}- {section.title} ({section.own_word_count}/{section.total_word_count})")
    
    for child in section.children:
        print_toc(child)

import argparse
import json

# ... (keep existing helper functions: _strip_noncounting, _wc, count_words, compute_breakdown, strip_frontmatter, Section, parse_markdown, print_toc)

def main():
    parser = argparse.ArgumentParser(description="Zettelkasten Word Counter & Breakdown Utility")
    parser.add_argument("file", nargs="?", help="Markdown file to analyze (reads from stdin if omitted)")
    parser.add_argument("--json", action="store_true", help="Output breakdown as JSON")
    parser.add_argument("--range", help="Analyze specific line range (e.g., '10-50')")
    parser.add_argument("--toc", action="store_true", help="Only show the hierarchical TOC")
    args = parser.parse_args()

    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: File {args.file} not found.")
            sys.exit(1)
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read()
    else:
        if sys.stdin.isatty():
            parser.print_help()
            sys.exit(0)
        content = sys.stdin.read()

    if not content:
        return

    # Handle line ranges (1-indexed)
    if args.range:
        try:
            start, end = map(int, args.range.split("-"))
            lines = content.splitlines()
            content = "\n".join(lines[start-1:end])
        except ValueError:
            print("Error: Invalid range format. Use 'start-end' (e.g. 10-50)")
            sys.exit(1)

    if args.json:
        root = parse_markdown(content)
        breakdown = compute_breakdown(strip_frontmatter(content))
        output = {
            "total": root.total_word_count,
            "unfiltered": root.total_unfiltered_word_count,
            "breakdown": breakdown,
            "hierarchy": []
        }
        def section_to_dict(s):
            return {
                "title": s.title,
                "own_words": s.own_word_count,
                "total_words": s.total_word_count,
                "children": [section_to_dict(c) for c in s.children]
            }
        output["hierarchy"] = [section_to_dict(c) for c in root.children]
        print(json.dumps(output, indent=2))
        return

    root = parse_markdown(content)

    if args.toc:
        print_toc(root)
        return

    print(f"Total Word Count: {root.total_word_count} ({root.total_unfiltered_word_count})")
    print("-" * 30)

    breakdown = compute_breakdown(strip_frontmatter(content))
    print("Breakdown (words):")
    print(f"  Body prose:        {breakdown['body']}")
    print(f"  Proper footnotes:  {breakdown['proper_footnotes']}")
    print(f"  Inline footnotes:  {breakdown['inline_footnotes']}")
    print(f"  Draftnotes:        {breakdown['draftnotes']}")
    if breakdown['keepnotes']:
        print(f"  Keepnotes:         {breakdown['keepnotes']}")
    print("-" * 30)
    print("Hierarchical TOC (own/total words):")
    print_toc(root)

if __name__ == "__main__":
    main()
