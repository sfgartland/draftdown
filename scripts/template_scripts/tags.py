"""
tags.py — Generic tag listing template script.

Usage in markdown:
    <!--_start: tags.py todo followup-->
    <!--_end-->

Each positional argument is treated as a tag name. For each note matching
the tag, shows the note link with the inline tagged text as sub-bullets.
"""

import os

from _lib import get_note_paths_for_tag, extract_tagged_lines


def render(*args: str, caller_filepath: str | None = None) -> str:
    """
    For each tag, list matching notes with their inline tagged text as sub-bullets.
    Tags with no notes are silently skipped.
    The caller_filepath (set by the template watcher) is excluded from results
    to prevent self-referential recursion.
    """
    if not args:
        return "<!-- tags.py: no tags specified -->"

    # Normalise the caller path so we can reliably compare
    caller_abs = os.path.abspath(caller_filepath) if caller_filepath else None

    sections = []
    for tag in args:
        pairs = get_note_paths_for_tag(tag)
        if not pairs:
            continue

        entries = []
        for rel_path, abs_path in pairs:
            # Skip the file that contains this template to avoid recursion
            if caller_abs and os.path.abspath(abs_path) == caller_abs:
                continue
            items = extract_tagged_lines(abs_path, tag, strip_tag=False)
            entry_lines = [f"- [[{rel_path}]]"]
            for item in items:
                entry_lines.append(f"  > {item}")
            # Join blockquotes with blank lines between them for correct parsing
            entries.append("\n\n".join(entry_lines))

        if entries:
            sections.append("\n\n\n".join(entries))

    return "\n\n\n".join(sections) if sections else "<!-- no notes found -->"
