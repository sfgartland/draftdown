#!/usr/bin/env python3
"""Check draft citations against a quote bank.

Part of the paper-pipeline skill: research/quote-bank.md is the only
permitted citation source for pipeline-authored drafts. Every bracketed
pandoc citation [@key, p. N] in the draft must name a bank key, and its
pages must fall inside pages the bank covers for that key.

Bank grammar:  "## @key" opens a source; "### p. N" / "### pp. N-M"
opens a quote entry under it; all other lines are ignored.

Known limit: a citation listing discrete pages ("pp. 219, 221") is
checked only against its first page/range.

Usage: python3 quotebank_lint.py <draft.md> <quote-bank.md>
Exit 1 if any errors (unknown key / uncovered page); warnings don't fail.
"""
import re
import sys

RE_BANK_KEY = re.compile(r'^## @([A-Za-z][A-Za-z0-9_:.\-]*)\s*$')
RE_BANK_PAGES = re.compile(r'^### pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*$')
RE_FENCE = re.compile(r'^(```|~~~)')
RE_INLINE_CODE = re.compile(r'`[^`]*`')
RE_BRACKET = re.compile(r'\[([^\[\]]*)\]')
RE_CITE_KEY = re.compile(r'@([A-Za-z][A-Za-z0-9_:.\-]*)')
RE_CITE_PAGES = re.compile(r'pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?')


def parse_quote_bank(text):
    """Map bank keys (without @) to inclusive (start, end) page ranges."""
    bank = {}
    current = None
    for line in text.splitlines():
        m = RE_BANK_KEY.match(line)
        if m:
            current = m.group(1)
            bank.setdefault(current, [])
            continue
        m = RE_BANK_PAGES.match(line)
        if m and current is not None:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else start
            bank[current].append((start, end))
    return bank


def parse_citations(text):
    """Yield (line_no, key, pages) for bracketed citations in the draft.

    pages is (start, end) or None. Fenced blocks, inline code spans, and
    footnote refs like [^n1] are skipped — draft notes live there.
    """
    cites = []
    in_fence = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if RE_FENCE.match(line.strip()):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = RE_INLINE_CODE.sub('', line)
        for bracket in RE_BRACKET.finditer(line):
            content = bracket.group(1)
            if content.startswith('^') or '@' not in content:
                continue
            for item in content.split(';'):
                mk = RE_CITE_KEY.search(item)
                if not mk:
                    continue
                mp = RE_CITE_PAGES.search(item)
                pages = None
                if mp:
                    start = int(mp.group(1))
                    end = int(mp.group(2)) if mp.group(2) else start
                    pages = (start, end)
                cites.append((line_no, mk.group(1), pages))
    return cites


def _covered(page, ranges):
    return any(a <= page <= b for a, b in ranges)


def check(draft_text, bank_text):
    """Return (errors, warnings) as lists of message strings."""
    bank = parse_quote_bank(bank_text)
    errors, warnings = [], []
    for line_no, key, pages in parse_citations(draft_text):
        if key not in bank:
            errors.append(f"line {line_no}: @{key} not in quote bank")
            continue
        if pages is None:
            warnings.append(f"line {line_no}: @{key} cited without page number")
            continue
        for page in sorted({pages[0], pages[1]}):
            if not _covered(page, bank[key]):
                errors.append(
                    f"line {line_no}: @{key} p. {page} not covered by quote bank")
    return errors, warnings


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1], encoding='utf-8') as f:
        draft = f.read()
    with open(argv[2], encoding='utf-8') as f:
        bank = f.read()
    errors, warnings = check(draft, bank)
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
