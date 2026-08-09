#!/usr/bin/env python3
"""CLI and TOC presentation for the shared DraftDown word-count engine."""

import argparse
import json
import os
import sys

from draftdown import (
    Section,
    compute_breakdown,
    count_words,
    parse_markdown,
    strip_frontmatter,
)

__all__ = [
    "Section",
    "compute_breakdown",
    "count_words",
    "parse_markdown",
    "strip_frontmatter",
]


def print_toc(section: Section) -> None:
    """Print a hierarchical TOC with each section's own and total counts."""
    if section.level > 0:
        indent = "  " * (section.level - 1)
        print(
            f"{indent}- {section.title} "
            f"({section.own_word_count}/{section.total_word_count})"
        )

    for child in section.children:
        print_toc(child)


def _section_to_dict(section: Section) -> dict:
    return {
        "title": section.title,
        "own_words": section.own_word_count,
        "total_words": section.total_word_count,
        "children": [_section_to_dict(child) for child in section.children],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Zettelkasten Word Counter & Breakdown Utility"
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Markdown file to analyze (reads from stdin if omitted)",
    )
    parser.add_argument("--json", action="store_true", help="Output breakdown as JSON")
    parser.add_argument(
        "--range", help="Analyze specific line range (e.g., '10-50')"
    )
    parser.add_argument(
        "--toc", action="store_true", help="Only show the hierarchical TOC"
    )
    args = parser.parse_args()

    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: File {args.file} not found.")
            sys.exit(1)
        with open(args.file, "r", encoding="utf-8") as handle:
            content = handle.read()
    else:
        if sys.stdin.isatty():
            parser.print_help()
            sys.exit(0)
        content = sys.stdin.read()

    if not content:
        return

    if args.range:
        try:
            start, end = map(int, args.range.split("-"))
            lines = content.splitlines()
            content = "\n".join(lines[start - 1:end])
        except ValueError:
            print("Error: Invalid range format. Use 'start-end' (e.g. 10-50)")
            sys.exit(1)

    root = parse_markdown(content)

    if args.json:
        output = {
            "total": root.total_word_count,
            "unfiltered": root.total_unfiltered_word_count,
            "breakdown": compute_breakdown(content),
            "hierarchy": [_section_to_dict(child) for child in root.children],
        }
        print(json.dumps(output, indent=2))
        return

    if args.toc:
        print_toc(root)
        return

    print(
        f"Total Word Count: {root.total_word_count} "
        f"({root.total_unfiltered_word_count})"
    )
    print("-" * 30)

    breakdown = compute_breakdown(content)
    print("Breakdown (words):")
    print(f"  Body prose:        {breakdown['body']}")
    print(f"  Proper footnotes:  {breakdown['proper_footnotes']}")
    print(f"  Inline footnotes:  {breakdown['inline_footnotes']}")
    print(f"  Draftnotes:        {breakdown['draftnotes']}")
    if breakdown["keepnotes"]:
        print(f"  Keepnotes:         {breakdown['keepnotes']}")
    print("-" * 30)
    print("Hierarchical TOC (own/total words):")
    print_toc(root)


if __name__ == "__main__":
    main()
