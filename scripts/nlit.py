import os
import subprocess
import argparse
from difflib import SequenceMatcher
from iterfzf import iterfzf

from zk_utils import (
    ZK_ROOT, SOURCES_DIR, ZK_BINARY,
    select_tags, format_tags_for_frontmatter,
    finalize_field, normalize_authors, escape_zk_arg,
    sanitize_filename_part, format_wikilinks_for_frontmatter,
    format_author_string, slugify,
)
from bib_utils import (
    MANUAL_LABEL, FZF_EXTRA,
    load_bib_library, build_bib_lookup, decode_entry,
    get_val, get_year, get_author_bib,
)

# --- CONFIG ---
THRESHOLD = 0.85  # Similarity threshold for duplicate detection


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
        # Non-interactive / automated mode
        selected = {
            'title': args.title or '',
            'author': args.author or 'Unknown',
            'year': args.year or '????',
            'key': args.key or '',
            'shorttitle': args.shorttitle or '',
        }

    else:
        # Interactive mode: pick from Zotero library via fzf
        library = load_bib_library()
        if library is None:
            return

        try:
            lookup = build_bib_lookup(library)
            choice = iterfzf(lookup.keys(), __extra__=FZF_EXTRA)

            if not choice:
                print("Cancelled.")
                return

            if choice == MANUAL_LABEL:
                selected = {'title': '', 'author': '', 'year': '', 'key': '', 'shorttitle': ''}
            else:
                key = lookup[choice]
                decoded = decode_entry(library.entries_dict[key], library)
                selected = {
                    'title': get_val(decoded, 'title'),
                    'author': get_author_bib(decoded),
                    'year': get_year(decoded),
                    'key': decoded.key,
                    'shorttitle': get_val(decoded, 'shorttitle'),
                }
        except Exception as e:
            print(f"Error during Zotero selection: {e}")
            return

    # --- Wizard: Finalize Fields ---
    print("\n📝 Finalizing Metadata...")

    def get_existing_metadata():
        """Scan SOURCES_DIR for existing authors and citation keys."""
        authors, keys = set(), set()
        if not os.path.exists(SOURCES_DIR):
            return [], []
        for f in os.listdir(SOURCES_DIR):
            if not f.endswith('.md'):
                continue
            path = os.path.join(SOURCES_DIR, f)
            try:
                with open(path, 'r', errors='ignore') as fh:
                    for line in fh:
                        if line.startswith('author:'):
                            val = line.split(':', 1)[1].strip().replace('[', '').replace(']', '')
                            if val:
                                authors.add(val)
                        elif line.startswith('citation_key:'):
                            val = line.split(':', 1)[1].strip().strip('"').strip("'")
                            if val:
                                keys.add(val)
            except Exception:
                pass
        return sorted(authors), sorted(keys)

    if args.title:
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

    # Duplicate detection (interactive only)
    if not args.title:
        existing_files = [f for f in os.listdir(SOURCES_DIR) if f.endswith('.md')]
        for f in existing_files:
            if final_key and final_key in f:
                if input(f"🚫 Key collision: {final_key} in {f}\nOpen existing? (Y/n): ").lower() != 'n':
                    subprocess.run([ZK_BINARY, "edit", os.path.join(SOURCES_DIR, f), "--notebook-dir", ZK_ROOT])
                    return
            similarity = SequenceMatcher(None, final_title.lower(), f.lower()).ratio()
            if similarity > THRESHOLD:
                if input(f"⚠️  Similar note found: {f}\nOpen this instead? (Y/n): ").lower() != 'n':
                    subprocess.run([ZK_BINARY, "edit", os.path.join(SOURCES_DIR, f), "--notebook-dir", ZK_ROOT])
                    return

    # Build template variables
    authors_clean = normalize_authors(final_author)
    authors_list = [a.strip() for a in authors_clean.split(' and ')]

    formatted_author_full = format_wikilinks_for_frontmatter(authors_list)
    author_name_string = format_author_string(authors_list)
    primary_author = authors_list[0]
    author_last = sanitize_filename_part(primary_author.split(' ')[-1].strip())

    # Convert straight double-quotes to typographic quotes so the title is
    # safe to embed in the YAML frontmatter (template: title: "{{title}}").
    # Straight quotes inside a YAML double-quoted string break parsing.
    def to_smart_quotes(s):
        import re
        s = re.sub(r'(^|[\s(\[{<])"', '\1\u201c', s)    # opening "
        s = s.replace('"', '\u201d')                       # closing "
        return s

    final_title = to_smart_quotes(final_title)

    slug_base = selected.get('shorttitle') or final_title
    slug_title = slugify(slug_base) or "note"

    try:
        subprocess.run([
            ZK_BINARY, "new", "sources",
            "--no-input",
            "--notebook-dir", ZK_ROOT,
            "--template", "literature.md",
            "--extra", f"author_full={escape_zk_arg(formatted_author_full)}",
            "--extra", f"author_name_string={escape_zk_arg(author_name_string)}",
            "--extra", f"author_last={escape_zk_arg(author_last)}",
            "--extra", f"year={escape_zk_arg(final_year)}",
            "--extra", f"year_filename={escape_zk_arg(sanitize_filename_part(final_year))}",
            "--extra", f"key={escape_zk_arg(final_key)}",
            "--extra", f"slug_title={slug_title}",
            "--extra", f"tags={escape_zk_arg(tags_str)}",
            "-t", final_title,
        ], cwd=ZK_ROOT, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error creating note: {e}")


if __name__ == "__main__":
    main()
