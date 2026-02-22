"""
_lib.py — Shared helper library for template scripts.

Template scripts can import from this module:

    from _lib import zk_list_by_tag, zk_list, get_note_paths_for_tag, extract_tagged_lines

The template watcher adds the template_scripts/ directory to sys.path,
so this import works without any path manipulation in the scripts themselves.
"""

import os
import re
import subprocess

# Vault root is three levels up from this file: _lib.py -> template_scripts/ -> scripts/ -> vault
VAULT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def zk_list(
    *,
    tag: str | None = None,
    tags: list[str] | None = None,
    fmt: str = "- [{{title}}]({{path}})",
    extra_args: list[str] | None = None,
) -> str:
    """
    Run `zk list` with optional tag filters and return formatted markdown output.

    Args:
        tag:        Single tag to filter by (convenience shorthand).
        tags:       List of tags; notes must match ALL of them.
        fmt:        zk --format string (default: markdown list item with wikilink).
        extra_args: Any additional CLI args passed verbatim to `zk list`.

    Returns:
        Markdown string, or None if no notes found, or an error block if zk fails.
    """
    cmd = ["zk", "list", f"--format={fmt}"]

    if tag:
        cmd += ["--tag", tag]
    if tags:
        for t in tags:
            cmd += ["--tag", t]
    if extra_args:
        cmd += extra_args

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=VAULT_ROOT)
        output = result.stdout.strip()
        return output if output else None
    except subprocess.CalledProcessError as e:
        return f"**zk error:**\n```\n{e.stderr.strip()}\n```"
    except FileNotFoundError:
        return "**Error:** `zk` command not found. Ensure it is installed and in PATH."


def zk_list_by_tag(tag: str, fmt: str = "- [{{title}}]({{path}})") -> str | None:
    """Convenience wrapper: list notes for a single tag. Returns None if no notes."""
    return zk_list(tag=tag, fmt=fmt)


def get_note_paths_for_tag(tag: str) -> list[tuple[str, str]]:
    """
    Returns list of (relative_path, abs_path) for notes tagged with `tag`.
    abs_path is derived from VAULT_ROOT + rel_path so it is always correct,
    even when zk's own absPath points to a different mount (e.g. a Windows path).
    """
    try:
        result = subprocess.run(
            ["zk", "list", "--tag", tag, "--format={{path}}"],
            capture_output=True, text=True, check=True, cwd=VAULT_ROOT,
        )
        pairs = []
        for line in result.stdout.strip().splitlines():
            rel = line.strip()
            if not rel:
                continue
            abs_p = os.path.join(VAULT_ROOT, rel)
            pairs.append((rel, abs_p))
        return pairs
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []


def extract_tagged_lines(abs_path: str, tag: str, strip_tag: bool = True) -> list[str]:
    """
    Read a note file and return lines that contain the inline #tag marker.
    YAML frontmatter lines are ignored.

    Args:
        strip_tag: If True (default), removes the #tag marker and leading
                   list/checkbox prefixes. If False, returns the full trimmed line.
    """
    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return []

    results = []
    in_frontmatter = False
    for i, line in enumerate(lines):
        if i == 0 and line.strip() == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if line.strip() == "---":
                in_frontmatter = False
            continue

        if re.search(rf"#{re.escape(tag)}\b", line, re.IGNORECASE):
            if strip_tag:
                clean = re.sub(rf"\s*#{re.escape(tag)}\b", "", line, flags=re.IGNORECASE).strip()
                clean = re.sub(r"^-\s*\[.\]\s*", "", clean)  # - [ ] or - [x]
                clean = re.sub(r"^-\s+", "", clean)           # bare - item
            else:
                clean = line.strip()
            if clean:
                results.append(clean)
    return results
