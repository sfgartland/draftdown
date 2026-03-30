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
ZK_BINARY = os.environ.get("ZK_BINARY", "zk")

def extract_aliases(filepath: str) -> list[str]:
    """Extracts the 'alias' array from the YAML frontmatter of a markdown file without external libraries."""
    if not filepath or not os.path.exists(filepath):
        return []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        return extract_field_raw(content, "alias")
    except Exception:
        pass
    return []

def extract_strings(item) -> list[str]:
    """Recursively extract strings from deeply nested lists and dicts.
    This is necessary because ZK parses YAML wikilinks like `[[Name]]` as nested arrays."""
    if isinstance(item, str):
        return [item]
    elif isinstance(item, list):
        res = []
        for i in item:
            res.extend(extract_strings(i))
        return res
    elif isinstance(item, dict):
        res = []
        for k, v in item.items():
            res.extend(extract_strings(k))
            res.extend(extract_strings(v))
        return res
    elif item is not None:
        return [str(item)]
    return []

def extract_field_raw(raw_content: str, field_name: str, is_array: bool = False) -> list[str]:
    """Custom regex extractor to safely pull specific frontmatter fields from the raw text 
    without relying on strict YAML syntax parsing. Useful for extracting broken wikilinks."""
    if not raw_content:
        return []

    # Find where frontmatter ends
    if not raw_content.startswith("---\n"):
        return []
    end_idx = raw_content.find("\n---", 4)
    if end_idx == -1:
        return []

    fm = raw_content[:end_idx]
    
    # We match the key `field_name:` and capture everything up to the next non-indented key
    pattern = rf"^{field_name}:\s*(.*?)(?=\n^[a-zA-Z0-9_-]+:|\Z)"
    match = re.search(pattern, fm, re.MULTILINE | re.DOTALL)
    if not match:
        return []
        
    val_str = match.group(1).strip()
    
    # Pre-process: strip YAML block markers if present at start
    if val_str.startswith('|') or val_str.startswith('>'):
        val_str = val_str[1:].lstrip('\n ')

    # Function to strip YAML comments while respecting wikilinks/quotes
    def strip_comment(text):
        # Very basic comment stripping: split by # if not preceded by [
        # (This is a heuristic to avoid breaking [[Link#Heading]])
        parts = re.split(r'(?<!\[)#', text, maxsplit=1)
        return parts[0].strip()

    items = []
    # If it's a bracketed list `[ "a", "b" ]` but NOT a single wikilink `[[a]]`
    if val_str.startswith("[") and val_str.endswith("]") and not val_str.startswith("[["):
        inner = val_str[1:-1]
        for part in inner.split(","):
            items.append(strip_comment(part).strip(" '\"[]"))
    else:
        lines = val_str.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith("- "):
                items.append(strip_comment(line[2:]).strip(" '\""))
            elif line:
                if not is_array:
                    # Single value across potentially multiple lines (if it was a block style)
                    # or just a single line value. 
                    # If we aren't expecting an array, don't split by commas.
                    items.append(strip_comment(line).strip(" '\""))
                else:
                    # Split by commas that aren't inside wikilinks!
                    # This protects `[[LastName, FirstName]]` but correctly splits `[[A]], [[B]]` or `A, B`
                    processed_line = strip_comment(line)
                    for part in re.split(r',\s*(?![^\[]*\]\])', processed_line):
                        if part.strip():
                            items.append(part.strip(" '\""))
                
    # If not is_array, we might have captured multiple lines that should be joined if it was a block
    if not is_array and len(items) > 1:
        return [" ".join(items).strip()]
        
    return items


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
    cmd = [ZK_BINARY, "list", f"--format={fmt}"]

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
            [ZK_BINARY, "list", "--tag", tag, "--format={{path}}"],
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
