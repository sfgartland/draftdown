"""
Shared BibTeX utilities for nlit.py and nlecture.py.

Provides a unified interface for:
- Parsing the Zotero BibTeX library
- Building a consistent fzf lookup table
- Decoding selected entries (LaTeX → Unicode)
- Extracting author/year/title fields
"""
import os
import re
import time
import bibtexparser
from bibtexparser.middlewares import LatexDecodingMiddleware

from zk_utils import normalize_authors

BIB_PATH = os.path.expanduser("~/ku_leuven_library.bib")
MANUAL_LABEL = "✍️  MANUAL ENTRY (Skip Zotero Selection)"

# Shared fzf parameters for all Zotero pickers
FZF_EXTRA = [
    "--exact",
    "--height=40%",
    "--border",
    "--layout=reverse",
    "--prompt=Select Zotero entry> ",
]


def get_val(entry, field_name, default=''):
    """Robustly extract a string value from a bibtexparser v2 entry."""
    val = entry.get(field_name)
    if val is None:
        return default
    if hasattr(val, 'value'):
        return str(val.value).strip()
    return str(val).strip()


def get_year(entry):
    """
    Extract year from origdate, year, or date fields.
    Joins multiple 4-digit years found in one field with '/'.
    Returns '????' if nothing is found.
    """
    for field in ['origdate', 'year', 'date']:
        val = get_val(entry, field).strip()
        if val:
            matches = re.findall(r'\d{4}', val)
            if matches:
                return "/".join(matches)
    return '????'


def get_author_bib(entry):
    """
    Get a normalized author string from a bibtex entry.
    Priority: author → namea (BibLaTeX collaborator field) → editor.
    All values pass through normalize_authors, which handles:
      - 'Last, First' comma format
      - BibLaTeX given=/family= KV format
      - Multiple authors separated by ' and '
    """
    for field in ['author', 'namea', 'editor']:
        val = get_val(entry, field)
        if isinstance(val, list):
            val = ' and '.join(str(v) for v in val if v)
        if val:
            return normalize_authors(val)
    return 'Unknown'


def load_bib_library():
    """
    Parse the BibTeX library at BIB_PATH.
    Returns the library object, or None on error.
    """
    if not os.path.exists(BIB_PATH):
        print(f"BibTeX file not found: {BIB_PATH}")
        return None
    print("Parsing Zotero Library...", end="", flush=True)
    start = time.time()
    try:
        with open(BIB_PATH, encoding='utf-8') as f:
            library = bibtexparser.parse_string(f.read())
        print(f" Done ({time.time() - start:.2f}s)")
        return library
    except Exception as e:
        print(f"\nError parsing BibTeX: {e}")
        return None


def build_bib_lookup(library):
    """
    Build a dict mapping fzf display labels to BibTeX keys.

    Label format: "Author (Year) | Title [key]"
    The first entry is always MANUAL_LABEL → None.
    """
    lookup = {MANUAL_LABEL: None}
    for entry in library.entries:
        if entry.__class__.__name__ == 'ParsingFailedBlock' or not hasattr(entry, 'key'):
            continue
        author = get_author_bib(entry)
        year = get_year(entry)
        title = get_val(entry, 'title') or '(no title)'
        label = f"{author} ({year}) | {title} [{entry.key}]"
        lookup[label] = entry.key
    return lookup


def decode_entry(entry, library):
    """Decode a single bibtexparser entry (LaTeX → Unicode)."""
    decoder = LatexDecodingMiddleware()
    return decoder.transform_entry(entry, library)
