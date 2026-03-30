import os
import subprocess
import bibtexparser
from bibtexparser.middlewares import ResolveStringReferencesMiddleware
from bibtexparser.middlewares import LatexDecodingMiddleware
from iterfzf import iterfzf
from difflib import SequenceMatcher
import json

import argparse
from zk_utils import (
    ZK_ROOT, SOURCES_DIR, ZK_BINARY,
    get_recent_tags, select_tags, format_tags_for_frontmatter, 
    finalize_field, normalize_authors, escape_zk_arg,
    sanitize_filename_part, format_wikilinks_for_frontmatter,
    format_author_string
)

# --- CONFIG ---
BIB_PATH = os.path.expanduser("~/ku_leuven_library.bib")
THRESHOLD = 0.85 # Similarity for duplicate detection


def get_val(entry, field_name, default=''):
    """Robustly extract value from bibtexparser entry (v1 or v2)."""
    val = entry.get(field_name)
    if val is None:
        return default
    # v2 returns a Field object with .value attribute
    if hasattr(val, 'value'):
        return str(val.value).strip()
    # v1 returns a wrapper or string
    if hasattr(val, 'get'): # v1 might return a dict sometimes?
        return str(val.get('value', default)).strip()
    return str(val).strip()


# Helper for cleaning author strings to "First Last" format
# normalize_authors imported from zk_utils

def get_author(entry):
    # Retrieve raw author string using helper
    auth = get_val(entry, 'author', 'Unknown')
    # Handle potential list if parsing middleware is active
    if isinstance(auth, list): 
        auth = auth[0]
    return normalize_authors(auth)

# get_recent_tags imported from zk_utils

import re

# ... existing code ...

import time

# ... existing code ...

# Pre-compile regex for speed
YEAR_REGEX = re.compile(r'\d{4}')

def get_year(entry):
    """Extract year from origdate, year, or date."""
    for field in ['origdate', 'year', 'date']:
        val = get_val(entry, field).strip()
        if val:
            # Find all 4-digit years and join them with slashes
            matches = re.findall(r'\d{4}', val)
            if matches:
                return "/".join(matches)
    return '????'

def main():
    parser = argparse.ArgumentParser(description="Create a new literature note.")
    parser.add_argument("--key", help="Citation Key (BibTeX)")
    parser.add_argument("--author", help="Author(s), comma separated")
    parser.add_argument("--title", help="Title")
    parser.add_argument("--year", help="Year")
    parser.add_argument("--tags", help="Tags, comma separated")
    parser.add_argument("--shorttitle", help="Short Title (for slug)")
    args = parser.parse_args()

    selected = {}
    
    if args.key or args.title:
        # Automated mode via CLI
        selected = {
            'title': args.title or 'Untitled',
            'author': args.author or 'Unknown',
            'year': args.year or '????',
            'key': args.key or '',
            'shorttitle': args.shorttitle or ''
        }
        
    else:
        # Interactive Mode
        # 1. Faster Parsing (V2 Logic)
        print("Parsing Zotero Library...", end="", flush=True)
        start_parse = time.time()
        try:
            with open(BIB_PATH, encoding='utf-8') as f:
                # Use the fast parse_string/file with default settings
                library = bibtexparser.parse_string(f.read())
            print(f" Done ({time.time() - start_parse:.2f}s)")
            
            # 2. Build Lookup for fzf
            lookup = {}
            MANUAL_LABEL = "✍️  MANUAL ENTRY (Skip Zotero Selection)"
            lookup[MANUAL_LABEL] = {
                'title': '',
                'author': '',
                'year': '',
                'key': ''
            }
            for entry in library.entries:
                if isinstance(entry, bibtexparser.model.ParsingFailedBlock):
                    continue

                author = get_author(entry)
                year = get_year(entry)
                title = get_val(entry, 'title', 'Untitled')
                bibkey = entry.key
                
                label = f"{author} ({year}) | {title} [{bibkey}]"
                lookup[label] = {
                    'title': str(title),
                    'author': author,
                    'year': str(year),
                    'key': bibkey
                }
            
            # 3. Search (using fzf --exact for stricter matching)
            choice = iterfzf(lookup.keys(), __extra__=["--exact", "--height=20%", "--border", "--layout=reverse"])
            if not choice: 
                print("Cancelled.")
                return
            
            # Check for manual entry
            if choice == MANUAL_LABEL:
                # Create empty dict structure
                selected = {
                    'title': '',
                    'author': '',
                    'year': '',
                    'key': '',
                    'shorttitle': '' 
                }
            else:
                # Efficient approach:
                # We find the entry in library by key.
                key = lookup[choice]['key']
                original_entry = library.entries_dict[key]
                
                # decode JUST this entry
                decoder = LatexDecodingMiddleware()
                decoded_entry = decoder.transform_entry(original_entry, library)
                
                # Now update our selected dict with decoded values
                selected = {
                    'title': get_val(decoded_entry, 'title', 'Untitled'),
                    'author': get_author(decoded_entry),
                    'year': get_year(decoded_entry),
                    'key': decoded_entry.key,
                    'shorttitle': get_val(decoded_entry, 'shorttitle', '')
                }
        except Exception as e:
            print(f"Error parsing bibtex or selecting: {e}")
            return


    # Wizard: Finalize Fields
    print("\n📝 Finalizing Metadata...")

    def get_existing_metadata():
        """Scan SOURCES_DIR for existing authors and citation keys."""
        authors = set()
        keys = set()
        if not os.path.exists(SOURCES_DIR):
            return [], []
        
        for f in os.listdir(SOURCES_DIR):
            if not f.endswith('.md'): continue
            path = os.path.join(SOURCES_DIR, f)
            try:
                with open(path, 'r', errors='ignore') as file:
                    content = file.read()
                    # Simple extraction
                    for line in content.splitlines():
                        if line.startswith('author:'):
                            val = line.split(':', 1)[1].strip()
                            val = val.replace('[', '').replace(']', '')
                            if val: authors.add(val)
                        if line.startswith('citation_key:'):
                            val = line.split(':', 1)[1].strip()
                            val = val.replace('"', '').replace("'", "")
                            if val: keys.add(val)
            except:
                pass
        return sorted(list(authors)), sorted(list(keys))

    if args.title: # If CLI, maybe skip scanning?
         existing_authors, existing_keys = [], []
    else:
         existing_authors, existing_keys = get_existing_metadata()

    # Tag Selection
    if args.tags:
         final_tags = [t.strip() for t in args.tags.split(',')]
    elif args.title:
         final_tags = []
    else:
         final_tags = select_tags()
         
    # Format tags with # prefix and join, wrapped in quotes
    tags_str = format_tags_for_frontmatter(final_tags)
    print(f"Tags: {tags_str}")

    if args.title:
         final_author = selected['author']
         final_title = selected['title']
         final_year = selected['year']
         final_key = selected['key']
    else:
        final_author = finalize_field("Author", selected['author'], existing_authors, "Author")
        final_title = finalize_field("Title", selected['title'], [], "Title")
        final_year = finalize_field("Year", selected['year'], [], "Year")
        final_key = finalize_field("Key", selected['key'], existing_keys, "Key")

    # 4. Check for Duplicates (Only interactive)
    if not args.title:
        existing_files = [f for f in os.listdir(SOURCES_DIR) if f.endswith('.md')]
        for f in existing_files:
            # Exact Key Match
            if final_key in f:
                if input(f"🚫 Key collision: {final_key} in {f}\nOpen existing? (Y/n): ").lower() != 'n':
                    subprocess.run(["hx", os.path.join(SOURCES_DIR, f)])
                    exit()
            
            # Fuzzy Title Match
            similarity = SequenceMatcher(None, final_title.lower(), f.lower()).ratio()
            if similarity > THRESHOLD:
                if input(f"⚠️  Similar note found: {f}\nOpen this instead? (Y/n): ").lower() != 'n':
                    subprocess.run(["hx", os.path.join(SOURCES_DIR, f)])
                    exit()

    # Process authors for template and filename
    # Authors are already normalized to "First Last" and joined by " and "
    # Handle possible CLI raw string "First Last, Author Two" -> "First Last and Author Two"?
    # normalize_authors handles "and", ",".
    
    # If interactive final_author comes from normalize_authors logic via get_author.
    # If CLI, might need normalization.
    authors_clean = normalize_authors(final_author)
    authors_list = [a.strip() for a in authors_clean.split(' and ')]
    
    formatted_author_full = format_wikilinks_for_frontmatter(authors_list)
    author_name_string = format_author_string(authors_list)
    formatted_author_full_escaped = escape_zk_arg(formatted_author_full)

    # Extract last name for filename (author_last) from the primary author
    primary_author = authors_list[0]
    author_last = sanitize_filename_part(primary_author.split(' ')[-1].strip())

    # Prefer shorttitle if available, else use final_title
    slug_base = selected.get('shorttitle') or final_title
    from zk_utils import slugify
    slug_title = slugify(slug_base)
    
    if not slug_title:
        slug_title = "note"

    # Use relative path 'sources' to avoid symlink issues with absolute paths
    # Run inside ZK_ROOT so zk resolves paths correctly
    try:
        subprocess.run([
            ZK_BINARY, "new", "sources",
            "--no-input",
            "--notebook-dir", ZK_ROOT,
            "--template", "literature.md",
            "--extra", f"author_full={formatted_author_full_escaped}",
            "--extra", f"author_name_string={escape_zk_arg(author_name_string)}",
            "--extra", f"author_last={escape_zk_arg(author_last)}",
            "--extra", f"year={escape_zk_arg(final_year)}",
            "--extra", f"year_filename={escape_zk_arg(sanitize_filename_part(final_year))}",
            "--extra", f"key={escape_zk_arg(final_key)}",
            "--extra", f"slug_title={slug_title}",
            "--extra", f"tags={escape_zk_arg(tags_str)}",
            "-t", final_title
        ], cwd=ZK_ROOT, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error creating note: {e}")

if __name__ == "__main__":
    main()
