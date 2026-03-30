"""
followup.py — Show todo and followup items with their inline text.

For each note tagged 'todo' or 'followup', this script reads the note file
and extracts the specific lines that carry the #todo or #followup tag inline.
Each item is rendered as a block-quoted excerpt under its source note link.
"""

import re
import subprocess
from _lib import VAULT_ROOT, ZK_BINARY, get_note_paths_for_tag, extract_tagged_lines

# Tags to scan for and their display labels
TAGS = {
    "todo": "📋 To-Do",
    "followup": "🔄 Follow-Up",
}

# Matches a #tag at the end of a line (or anywhere inline)
TAG_INLINE_RE = re.compile(r"#(todo|followup)\b", re.IGNORECASE)


def render_section(tag: str, label: str) -> str:
    """Render the section for a single tag."""
    pairs = get_note_paths_for_tag(tag)
    if not pairs:
        return f"### {label}\n*No items found.*"

    lines = [f"### {label}"]
    for rel_path, abs_path in pairs:
        items = extract_tagged_lines(abs_path, tag)
        note_link = f"- [{rel_path}]({rel_path})"
        if items:
            lines.append(note_link)
            for item in items:
                lines.append(f"  - {item}")
        else:
            # Note is tagged but has no inline marker — list it plainly
            lines.append(note_link)

    return "\n".join(lines)


def render(*args) -> str:
    sections = [render_section(tag, label) for tag, label in TAGS.items()]
    return "\n\n".join(sections)
