"""
inbox.py — Inbox overview template script.

Usage in markdown:
    <!--_start: inbox.py-->
    <!--_end-->

Outputs:
  - Count of files in inbox/handnotes (excluding .trash)
  - Count of markdown files in inbox/ (excluding processednotes/)
  - Wikilink list of all those markdown files
"""

import os

# Vault root: two levels up from template_scripts/
VAULT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HANDNOTES_DIR = os.path.join(VAULT_ROOT, "inbox", "handnotes")
INBOX_DIR = os.path.join(VAULT_ROOT, "inbox")

EXCLUDE_DIRS = {"processednotes", ".trash"}


def _count_handnote_files() -> int:
    """Count all files in inbox/handnotes, excluding .trash."""
    count = 0
    if not os.path.isdir(HANDNOTES_DIR):
        return 0
    for root, dirs, files in os.walk(HANDNOTES_DIR):
        # Skip excluded directories
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        count += len(files)
    return count


def _collect_inbox_md_files() -> list[str]:
    """
    Collect all .md files under inbox/, excluding the processednotes/ folder.
    Returns relative paths from the vault root.
    """
    md_files = []
    if not os.path.isdir(INBOX_DIR):
        return md_files
    for root, dirs, files in os.walk(INBOX_DIR):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in sorted(files):
            if f.endswith(".md"):
                abs_path = os.path.join(root, f)
                rel_path = os.path.relpath(abs_path, VAULT_ROOT)
                md_files.append(rel_path)
    return sorted(md_files)


def render(*args, caller_filepath: str | None = None) -> str:
    handnote_count = _count_handnote_files()
    md_files = _collect_inbox_md_files()

    lines = []
    lines.append(f"**Handnotes to process:** {handnote_count}")
    lines.append(f"\n\n#### Inboxaa notes ({len(md_files)})")
    if md_files:
        for path in md_files:
            lines.append(f"- [[{path}]]")

    return "\n".join(lines)
