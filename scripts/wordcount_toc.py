#!/usr/bin/env python3
import sys
import re
import os
from typing import Tuple

def count_words(text: str) -> Tuple[int, int]:
    """Word counter that ignores code blocks, HTML comments, and formatting markers.
    Returns (filtered_count, unfiltered_count)."""
    # 1. Strip fenced code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    # 2. Strip inline code
    text = re.sub(r'`[^`]*?`', '', text)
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
    
    # Unfiltered count: excludes code, math, HTML comments but includes draftnotes/footnotes
    unfiltered_count = len(re.findall(r'\w+', text))

    # Strip ::: draftnote and ::: keepnote blocks
    text = re.sub(r':::\s*draftnote[\s\S]*?:::', '', text)
    text = re.sub(r':::\s*keepnote[\s\S]*?:::', '', text)
    # Strip pandoc inline footnotes: ^[something]
    text = re.sub(r'\^\[[\s\S]*?\]', '', text)

    # Filtered count: excludes draftnotes/keepnotes/footnotes as well
    filtered_count = len(re.findall(r'\w+', text))

    return filtered_count, unfiltered_count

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

def main():
    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        if not os.path.exists(file_path):
            print(f"Error: File {file_path} not found.")
            sys.exit(1)
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    else:
        # Check if stdin is empty
        if sys.stdin.isatty():
            print("Usage: python3 wordcount_toc.py <filename> OR pipe content to stdin")
            sys.exit(0)
        content = sys.stdin.read()

    if not content:
        print("No content provided.")
        return

    root = parse_markdown(content)
    
    print(f"Total Word Count: {root.total_word_count} ({root.total_unfiltered_word_count})")
    print("-" * 30)
    print("Hierarchical TOC (own/total words):")
    print_toc(root)

if __name__ == "__main__":
    main()
