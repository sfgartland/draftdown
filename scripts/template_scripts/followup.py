"""
followup.py — Show todo and followup items with their inline text.

For each note tagged 'todo' or 'followup', this script reads the note file
and extracts the specific lines that carry the #todo or #followup tag inline.
Each item is rendered as a block-quoted excerpt under its source note link.
"""

import re
import subprocess


# Tags to scan for and their display labels
TAGS = {
    "todo": "📋 To-Do",
    "followup": "🔄 Follow-Up",
}

# Matches a #tag at the end of a line (or anywhere inline)
TAG_INLINE_RE = re.compile(r"#(todo|followup)\b", re.IGNORECASE)


def get_note_paths_for_tag(tag: str) -> list[tuple[str, str]]:
    """
    Returns list of (relative_path, abs_path) for notes tagged with `tag`.
    """
    try:
        result = subprocess.run(
            ["zk", "list", "--tag", tag, f"--format={{{{path}}}}\t{{{{absPath}}}}"],
            capture_output=True, text=True, check=True,
        )
        pairs = []
        for line in result.stdout.strip().splitlines():
            if "\t" in line:
                rel, abs_p = line.split("\t", 1)
                pairs.append((rel.strip(), abs_p.strip()))
        return pairs
    except subprocess.CalledProcessError:
        return []
    except FileNotFoundError:
        return []


def extract_tagged_lines(abs_path: str, tag: str) -> list[str]:
    """
    Read a note file and return lines that contain the inline #tag marker.
    The tag marker itself is stripped from the returned text.
    """
    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return []

    results = []
    for line in lines:
        if re.search(rf"#{tag}\b", line, re.IGNORECASE):
            # Strip the tag and surrounding whitespace from the line
            clean = re.sub(rf"\s*#{tag}\b", "", line, flags=re.IGNORECASE).strip()
            # Skip YAML frontmatter lines (tags: field)
            if clean and not clean.startswith("tags:") and not clean.startswith("-"):
                results.append(clean)
    return results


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
