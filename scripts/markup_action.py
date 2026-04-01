#!/usr/bin/env python3
"""
Batch accept or reject all CriticMarkup in stdin.

Used as a Helix pipe command: select text with markup, then pipe through
this script with 'accept' or 'reject' as the argument.

Usage:
  echo "text with {++markup++}" | python3 markup_action.py accept
  echo "text with [--markup--]" | python3 markup_action.py reject
"""

import sys
import re


def main():
    if len(sys.argv) < 2:
        print("Usage: markup_action.py accept|reject", file=sys.stderr)
        sys.exit(1)

    action = sys.argv[1].lower()
    text = sys.stdin.read()

    if not text:
        sys.exit(0)

    # Addition: {++added++}
    def repl_add(m):
        return m.group(1) if action == "accept" else ""

    # Deletion: [--deleted--]
    def repl_del(m):
        return "" if action == "accept" else m.group(1)

    # Substitution: {~~orig~>new~~}
    def repl_sub(m):
        return m.group(2) if action == "accept" else m.group(1)

    new_text, c1 = re.subn(r"\{\+\+(.*?)\+\+\}", repl_add, text, flags=re.DOTALL)
    new_text, c2 = re.subn(r"\[--(.*?)--\]", repl_del, new_text, flags=re.DOTALL)
    new_text, c3 = re.subn(r"\{~~(.*?)~>(.*?)~~\}", repl_sub, new_text, flags=re.DOTALL)

    if c1 + c2 + c3 == 0:
        # No markup found — print original so Helix doesn't clear the selection
        print(text, end="")
    else:
        print(new_text, end="")


if __name__ == "__main__":
    main()
