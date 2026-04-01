#!/usr/bin/env python3
"""
Interactive CriticMarkup reviewer.

Steps through each CriticMarkup change in a file, showing context and
prompting the user to accept (y), reject (n), or quit (q).

Usage:
  python3 review_markup.py <file>
"""

import sys
import re
from rich.console import Console
from rich.prompt import Prompt

console = Console()

# CriticMarkup patterns
ADD_PAT = re.compile(r"\{\+\+(.*?)\+\+\}", re.DOTALL)
DEL_PAT = re.compile(r"\[--(.*?)--\]", re.DOTALL)
SUB_PAT = re.compile(r"\{~~(.*?)~>(.*?)~~\}", re.DOTALL)


def apply_markup(text):
    """Interactively resolve all CriticMarkup in text."""
    matches = []
    for m in ADD_PAT.finditer(text):
        matches.append(("add", m))
    for m in DEL_PAT.finditer(text):
        matches.append(("del", m))
    for m in SUB_PAT.finditer(text):
        matches.append(("sub", m))

    matches.sort(key=lambda x: x[1].start())

    if not matches:
        console.print("[green]No CriticMarkup found in file.[/green]")
        return text

    console.print(f"[bold cyan]Found {len(matches)} change(s) to review.[/bold cyan]\n")

    accepted = 0
    rejected = 0
    skipped = 0

    result = []
    last_end = 0

    for i, (m_type, m) in enumerate(matches):
        result.append(text[last_end : m.start()])

        # Show context around the change
        context_start = max(0, m.start() - 120)
        context_end = min(len(text), m.end() + 120)
        prefix = text[context_start : m.start()]
        suffix = text[m.end() : context_end]

        console.print(f"\n[bold cyan]--- Change {i + 1} of {len(matches)} ---[/bold cyan]")

        if m_type == "add":
            added = m.group(1)
            console.print(prefix + f"[black on green]{added}[/black on green]" + suffix)
            action = Prompt.ask(
                "[bold]Accept addition?[/bold]", choices=["y", "n", "q"], default="y"
            )
            if action == "q":
                result.append(text[m.start() :])
                skipped += len(matches) - i
                break
            elif action == "y":
                result.append(added)
                accepted += 1
            else:
                rejected += 1
        elif m_type == "del":
            deleted = m.group(1)
            console.print(prefix + f"[black on red]{deleted}[/black on red]" + suffix)
            action = Prompt.ask(
                "[bold]Accept deletion?[/bold]", choices=["y", "n", "q"], default="y"
            )
            if action == "q":
                result.append(text[m.start() :])
                skipped += len(matches) - i
                break
            elif action == "y":
                accepted += 1
            else:
                result.append(deleted)
                rejected += 1
        elif m_type == "sub":
            orig = m.group(1)
            new = m.group(2)
            console.print(
                prefix
                + f"[black on red]{orig}[/black on red]"
                + "[bold yellow] → [/bold yellow]"
                + f"[black on green]{new}[/black on green]"
                + suffix
            )
            action = Prompt.ask(
                "[bold]Accept substitution?[/bold]",
                choices=["y", "n", "q"],
                default="y",
            )
            if action == "q":
                result.append(text[m.start() :])
                skipped += len(matches) - i
                break
            elif action == "y":
                result.append(new)
                accepted += 1
            else:
                result.append(orig)
                rejected += 1

        last_end = m.end()
    else:
        # Loop completed without break
        result.append(text[last_end:])

    # Summary
    console.print(f"\n[bold]Summary:[/bold] accepted {accepted}, rejected {rejected}, skipped {skipped}")

    return "".join(result)


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 review_markup.py <file>")
        sys.exit(1)

    filepath = sys.argv[1]
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception as e:
        console.print(f"[red]Error reading file: {e}[/red]")
        sys.exit(1)

    new_text = apply_markup(text)

    if new_text != text:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_text)
        console.print(f"\n[bold green]File updated: {filepath}[/bold green]")
    else:
        console.print("\nNo changes made.")


if __name__ == "__main__":
    main()
