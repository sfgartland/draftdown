#!/usr/bin/env python3
"""Build the De Anima exam answers to Word (or clean markdown).

A stripped-down sibling of the philosophy-of-god generate_draft.py: the exam
cites Aristotle by Bekker number inline, so there is no bibliography, no
citeproc, and no LaTeX stage. What is left is comment-stripping, word counts
against the per-question limits, and pandoc.

    python build_exam.py                # clean .docx (submission build)
    python build_exam.py --annotated    # .docx with the comments left in
    python build_exam.py --format md    # clean .md instead
    python build_exam.py --wc           # word counts only, no build
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

# Shared draft-markup library, also used by the philgod/resem builders.
SCRIPTS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', '..', 'scripts')
)
sys.path.insert(0, SCRIPTS_DIR)
# DraftDown lives in scripts/public/ and is published separately.
sys.path.insert(0, os.path.join(SCRIPTS_DIR, 'public', 'draftdown'))
import draftdown

SOURCE_FILE = 'aristotle-submission.md'
REFERENCE_DOC = 'templates/reference_exam.docx'
OUTPUT_STEM = 'de-anima'

# Per-question limits from the assignment. Keys are matched as a substring of a
# heading, so they survive minor rewording of the rest of the heading; edit them
# here if the headings change.
WORD_LIMITS = {
    'DRAFT ANSWER — Question 1': 1000,
    'DRAFT ANSWER — Question 2': 400,
}

# Text that should never reach a submission. Warned about, never deleted --
# these are prose the author has to resolve, not markup the script can strip.
LEFTOVER_PATTERNS = [
    (re.compile(r'\?\?'), 'unresolved "??" query'),
    (re.compile(r'\(citation[^)]*\)', re.I), 'citation placeholder'),
    (re.compile(r'(?m)^>\s*\*\*Note:\*\*'), 'blockquote note to self'),
    (re.compile(r'\bTODO\b|\bTK\b'), 'TODO/TK marker'),
    (re.compile(r'\{(\+\+|--|~~|==|>>)'), 'leftover CriticMarkup'),
]

RE_HTML_COMMENT = re.compile(r'<!--[\s\S]*?-->')
RE_BLANK_RUN = re.compile(r'\n{3,}')


def run(command, capture=True):
    result = subprocess.run(
        command, shell=True, capture_output=capture, text=True
    )
    if result.returncode != 0:
        if capture:
            print(f"Error running: {command}\n{result.stderr}", file=sys.stderr)
        return None
    return result.stdout.strip() if capture else ''


def strip_comments(content):
    """Remove every draft marker, leaving the accepted-changes view.

    Headings and structure are untouched -- only markup that exists to talk
    about the draft rather than be part of it comes out.
    """
    content = draftdown.RE_FENCED_DRAFTNOTE.sub('', content)
    content = draftdown.RE_DIV_DRAFTNOTE.sub('', content)
    content = draftdown.RE_INLINE_DRAFTNOTE.sub('', content)
    content = RE_HTML_COMMENT.sub('', content)
    content = draftdown.transform_criticmarkup(content, mode='strip')
    return RE_BLANK_RUN.sub('\n\n', content)


def section_text(section):
    """All prose under a section, its own heading and its children's excluded."""
    parts = ['\n'.join(section.content_lines)]
    parts.extend(section_text(child) for child in section.children)
    return '\n'.join(parts)


def report_word_counts(content):
    """Print a count per heading; flag any section over its assignment limit.

    Counted on the accepted-changes view -- body prose plus proper footnotes,
    with draftnotes and inline notes excluded -- so the number does not move
    when you build clean instead of annotated.
    """
    root = draftdown.parse_markdown(content)
    over_limit = []

    def walk(section, depth):
        for child in section.children:
            words = draftdown.count_words(section_text(child))[0]
            limit = next(
                (v for k, v in WORD_LIMITS.items() if k in child.title), None
            )
            note = ''
            if limit is not None:
                slack = limit - words
                note = f"   [limit {limit:,}, {abs(slack)} {'over' if slack < 0 else 'left'}]"
                if slack < 0:
                    over_limit.append((child.title, words, limit))
            label = '  ' * depth + child.title[:52]
            print(f"  {label:<56} {words:>5,}{note}")
            walk(child, depth + 1)

    print("\nWord counts (body + footnotes, comments excluded):")
    walk(root, 0)
    print(f"  {'DOCUMENT TOTAL':<54} {draftdown.count_words(content)[0]:>5,}")

    for title, words, limit in over_limit:
        print(f"\n  WARNING: '{title}' is {words - limit} words over the {limit}-word limit.")
    return over_limit


def report_leftovers(content):
    """Warn about prose placeholders that survived the strip."""
    hits = []
    for pattern, label in LEFTOVER_PATTERNS:
        for match in pattern.finditer(content):
            line = content.count('\n', 0, match.start()) + 1
            context = content[max(0, match.start() - 40):match.end() + 40]
            context = ' '.join(context.split())
            hits.append((line, label, context))

    if hits:
        print("\nLeftover markers in the clean output (not removed -- fix these):")
        for line, label, context in sorted(hits):
            print(f"  line {line}: {label}\n      ...{context}...")
    return hits


def build_name(suffix, extension):
    """Name the output after the source file's git state, as the other builders do."""
    head = run(f'git log -1 --format=%h -- "{SOURCE_FILE}"') or ''
    dirty = run(f'git status --porcelain -- "{SOURCE_FILE}"')
    if dirty:
        stamp = f'{head}-uncommited' if head else 'uncommited'
    else:
        stamp = head or 'no-git'
    return f'{OUTPUT_STEM}-{stamp}{suffix}.{extension}'


def main():
    parser = argparse.ArgumentParser(
        description='Build the De Anima exam answers to .docx or clean .md.'
    )
    parser.add_argument(
        '--annotated', action='store_true',
        help='Keep the draft comments in the output (default strips them)'
    )
    parser.add_argument(
        '--format', choices=['docx', 'md'], default='docx',
        help='Output format (default: docx)'
    )
    parser.add_argument(
        '--wc', action='store_true',
        help='Print word counts and exit without building'
    )
    args = parser.parse_args()

    if not os.path.exists(SOURCE_FILE):
        print(f"Error: {SOURCE_FILE} not found.", file=sys.stderr)
        return 1

    with open(SOURCE_FILE, 'r', encoding='utf-8') as f:
        source = f.read()

    report_word_counts(source)
    if args.wc:
        return 0

    # Frontmatter always goes: its `title` would otherwise give pandoc a second
    # title on top of the document's own `# Aristotle submission` heading.
    content = draftdown.strip_frontmatter(source)
    if args.annotated:
        # Markers are left as written. Inline `? ...` notes stay backticked, so
        # Word renders them as monospace and they stay visibly distinct from
        # prose -- which native Pandoc spans would not, absent a styled template.
        suffix = '-annotated'
    else:
        content = strip_comments(content)
        report_leftovers(content)
        suffix = '-clean'

    output = build_name(suffix, args.format)
    print(f"\nGenerating {output}...")

    tmp = tempfile.NamedTemporaryFile(
        mode='w', suffix='.md', dir='.', delete=False, encoding='utf-8'
    )
    tmp.write(content)
    tmp.close()

    try:
        cmd = f'pandoc "{tmp.name}" -o "{output}" --wrap=none '
        if args.format == 'md':
            cmd += '-t markdown '
        elif os.path.exists(REFERENCE_DOC):
            cmd += f'--reference-doc="{REFERENCE_DOC}" '
        if run(cmd, capture=False) is None:
            return 1
    finally:
        os.remove(tmp.name)

    print("Done!")
    return 0


if __name__ == '__main__':
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
