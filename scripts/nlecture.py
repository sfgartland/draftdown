#!/usr/bin/env python3
import os
import subprocess
import re
import argparse
from datetime import datetime
import bibtexparser
from bibtexparser.middlewares import LatexDecodingMiddleware
import time
from iterfzf import iterfzf
from zk_utils import (
    ZK_ROOT, SOURCES_DIR, ZK_BINARY,
    get_zk_notes, select_tags, format_tags_for_frontmatter, 
    finalize_field, escape_zk_arg, normalize_authors, sanitize_filename_part, format_wikilinks_for_frontmatter,
    format_author_string, slugify
)

# --- CONFIG ---
BIB_PATH = os.path.expanduser("~/ku_leuven_library.bib")

def get_val(entry, field_name, default=''):
    """Robustly extract value from bibtexparser entry (v1 or v2)."""
    val = entry.get(field_name)
    if val is None:
        return default
    # v2 returns a Field object with .value attribute
    if hasattr(val, 'value'):
        return str(val.value).strip()
    return str(val).strip()

def get_author_lecture(entry):
    """
    Get author for lecture notes.
    Prioritizes 'author', then 'namea' (collaborator), then 'editor'.
    """
    def parse_kv_author(s):
        """Parse 'given=First, family=Last' style strings."""
        if 'given=' in s and 'family=' in s:
            parts = {}
            for chunk in s.split(','):
                if '=' in chunk:
                    k, v = chunk.split('=', 1)
                    parts[k.strip()] = v.strip()
            
            first = parts.get('given', '')
            last = parts.get('family', '')
            prefix = parts.get('prefix', '')
            
            full = f"{first} {prefix} {last}".replace('  ', ' ').strip()
            return full
        return s

    # Try author
    auth = get_val(entry, 'author')
    if auth: return normalize_authors(auth)
    
    # Try namea (often used for collaborator/lecturer in some styles)
    namea = get_val(entry, 'namea')
    if namea: 
        # Check for KV format
        if 'given=' in namea:
             # It might be multiple authors? simple hack for now
             # if 'and' in namea: ... TODO
             return parse_kv_author(namea)
        return normalize_authors(namea)
    
    # Try editor
    editor = get_val(entry, 'editor')
    if editor: return normalize_authors(editor)
    
    return "Unknown"

def get_year(entry):
    """Extract year from date fields."""
    for field in ['date', 'year', 'origdate']:
        val = get_val(entry, field).strip()
        if val:
            matches = re.findall(r'\d{4}', val)
            if matches:
                return matches[0] # Just return first year for simplicity
    return datetime.now().strftime("%Y")

def get_zotero_selection():
    """
    Interactive Zotero selection.
    Returns a dict with extracted metadata or None if cancelled.
    """
    print("Parsing Zotero Library...", end="", flush=True)
    start_parse = time.time()
    try:
        with open(BIB_PATH, encoding='utf-8') as f:
            library = bibtexparser.parse_string(f.read())
        print(f" Done ({time.time() - start_parse:.2f}s)")
        
        lookup = {}
        # Add Manual Entry Option
        MANUAL_LABEL = "✍️  MANUAL ENTRY (Skip Zotero Selection)"
        lookup[MANUAL_LABEL] = None

        for entry in library.entries:
            # Skip failed blocks or comments
            if entry.__class__.__name__ == 'ParsingFailedBlock' or not hasattr(entry, 'key'):
                continue
                
            title = get_val(entry, 'title', 'Untitled')
            author = get_author_lecture(entry)
            year = get_year(entry)
            bibkey = entry.key
            
            label = f"{title} ({author}, {year}) [{bibkey}]"
            lookup[label] = entry.key
            
        choice = iterfzf(lookup.keys(), __extra__=["--exact", "--height=40%", "--layout=reverse", "--prompt=Select Zotero Entry> "])
        if not choice or choice == MANUAL_LABEL:
            return None
            
        key = lookup[choice]
        entry = library.entries_dict[key]
        
        # Decode for clean text
        decoder = LatexDecodingMiddleware()
        decoded = decoder.transform_entry(entry, library)
        
        # Guess Subtype
        subtype_guess = "Lecture" # Default
        event = get_val(decoded, 'eventtitle', '')
        title_val = get_val(decoded, 'title', '')
        
        if 'seminar' in event.lower() or 'seminar' in title_val.lower():
            subtype_guess = "Seminar"
        elif 'conference' in event.lower() or 'conference' in title_val.lower():
            subtype_guess = "Conference"
        
        # Extract fields for lecture note
        return {
            'title': title_val,
            'author': get_author_lecture(decoded),
            'year': get_year(decoded),
            'date': get_val(decoded, 'date', ''),
            'key': decoded.key,
            'upstream': event,
            'description': get_val(decoded, 'note', '') or get_val(decoded, 'abstract', ''),
            'subtype': subtype_guess
        }
            
    except Exception as e:
        print(f"Error parsing Zotero library: {e}")
        return None

def get_authors_from_types(subtypes):
    """
    Get unique authors from notes that match specific subtypes.
    """
    print(f"Scanning for authors in {subtypes}...", end="", flush=True)
    authors = set()
    
    # Use zk list on the sources directory with absolute path
    # We use {{metadata.author}} and {{metadata.subtype}} for robust access
    try:
        cmd = [
            "zk", "list", 
            os.path.join(ZK_ROOT, "sources"),
            "--format", "{{metadata.author}} | {{metadata.subtype}}",
            "--notebook-dir", ZK_ROOT
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                if "|" not in line: continue
                auth_raw, st_raw = [p.strip() for p in line.split("|", 1)]
                
                if not auth_raw or auth_raw == "null": continue
                
                # Check subtype (case-insensitive)
                if st_raw and st_raw.lower() in [s.lower() for s in subtypes]:
                    # Extract authors (handles [[Name]] or plain Name)
                    matches = re.findall(r'\[\[(.*?)\]\]', auth_raw)
                    if matches:
                        for m in matches:
                            authors.add(m.strip())
                    else:
                        authors.add(auth_raw.strip())
    except Exception as e:
        print(f"Error scanning for authors: {e}")

    print(f" Done. Found {len(authors)} authors.")
    return sorted(list(authors))

def get_literature_notes():
    """
    Get all literature notes (sources) for fuzzy finding.
    Returns a dict of label -> path/key for selection.
    """
    print("Scanning literature...", end="", flush=True)
    literature = {}
    
    # Use zk list on the sources directory with absolute path
    # Format to extract title, path, citation_key and author
    try:
        cmd = [
            "zk", "list", 
            os.path.join(ZK_ROOT, "sources"),
            "--format", "{{metadata.title}} | {{path}} | {{metadata.citation_key}} | {{metadata.author}}",
            "--notebook-dir", ZK_ROOT
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                if "|" not in line: continue
                parts = [p.strip() for p in line.split("|")]
                if len(parts) < 4: continue
                
                title = parts[0] or 'Untitled'
                path = parts[1]
                key = parts[2] or ''
                author = parts[3] or 'Unknown'
                
                label = f"{title} ({author})"
                if key:
                    label += f" [{key}]"
                    
                literature[label] = {
                    'title': title,
                    'path': path, 
                    'key': key
                }
    except Exception as e:
        print(f"Error scanning literature: {e}")
        
    print(f" Done. Found {len(literature)} notes.")
    return literature

def get_titles_by_author(author, subtypes):
    """
    Get titles of existing notes for a specific author and subtypes.
    """
    print(f"Scanning titles for author '{author}'...", end="", flush=True)
    titles = set()
    
    # We list notes in the sources directory and filter by author and subtype
    # Use {{metadata.title}} | {{metadata.author}} | {{metadata.subtype}}
    try:
        cmd = [
            "zk", "list", 
            os.path.join(ZK_ROOT, "sources"),
            "--format", "{{metadata.title}} | {{metadata.author}} | {{metadata.subtype}}",
            "--notebook-dir", ZK_ROOT
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                if "|" not in line: continue
                parts = [p.strip() for p in line.split("|")]
                if len(parts) < 3: continue
                t, auth_raw, st_raw = parts
                
                if not t: continue
                
                # Check if this note is by the requested author and is a relevant subtype
                if st_raw and st_raw.lower() in [s.lower() for s in subtypes]:
                    if auth_raw and author in auth_raw:
                        titles.add(t)
    except Exception as e:
        print(f"Error scanning for titles: {e}")

    print(f" Done. Found {len(titles)} titles.")
    return sorted(list(titles))

def main():
    parser = argparse.ArgumentParser(description="Create a new lecture/seminar note.")
    parser.add_argument("--subtype", help="Type of note (Lecture, Seminar, Conference)")
    parser.add_argument("--author", help="Author name(s), comma separated")
    parser.add_argument("--title", help="Title of the note")
    parser.add_argument("--date", help="Date in YYYY-MM-DD format")
    parser.add_argument("--tags", help="Tags, comma separated")
    parser.add_argument("--upstream", help="Upstream class/event (wikilink)")
    parser.add_argument("--mentioned-thinkers", help="Wikilinks to mentioned thinkers, comma separated")
    parser.add_argument("--raw", help="Raw file links (images/PDFs), comma separated")
    parser.add_argument("--description", help="1-sentence description/abstract")
    parser.add_argument("--bibkey", help="Citation Key (if applicable)")
    parser.add_argument("--output-dir", help="Output directory for the new note (default: sources)")
    parser.add_argument("--dry-run", action="store_true", help="Print command but do not execute")
    parser.add_argument("--no-edit", action="store_true", help="Do not open editor after creation")
    
    args = parser.parse_args()
    
    # Defaults
    subtype = args.subtype
    author_list = [a.strip() for a in args.author.split(',')] if args.author else []
    title = args.title
    date_str = args.date or datetime.now().strftime("%Y-%m-%d")
    final_tags = [t.strip() for t in args.tags.split(',')] if args.tags else []
    lit_val = "" # TODO: Add flag if needed, or rely on interactive if not present (but CLI likely won't need it)
    
    # If interactive mode is needed (missing strictly required args)
    interactive = not (subtype and author_list and title)
    
    if interactive:
        # 0. Source Selection (Zotero First)
        # Only if we don't have basic args
        if not title and not author_list:
             z_data = get_zotero_selection()
             if z_data:
                # User selected something, pre-fill
                if not title: title = z_data['title']
                if not author_list: 
                    # Normalize authors returns "A and B", we need list ["A", "B"]
                    auth_str = z_data['author']
                    author_list = [a.strip() for a in auth_str.split(' and ')]
                if not args.date and z_data['date']:
                    date_str = z_data['date']
                
                # Update args for later use
                if not args.upstream: args.upstream = z_data['upstream']
                if not args.bibkey: args.bibkey = z_data['key']
                if not args.description: args.description = z_data['description']
                
                # Use guessed subtype if not already set
                if not subtype and z_data.get('subtype'):
                    subtype = z_data['subtype']
             else:
                # User cancelled Zotero selection (ESC), proceed to manual/search flow
                pass

        # 1. Subtype Selection
        if not subtype:
            print("Select Subtype:")
            subtypes = ["Lecture", "Seminar", "Conference"]
            subtype = iterfzf(subtypes, prompt="Type> ", __extra__=["--height=20%", "--layout=reverse"])
            if not subtype:
                print("Cancelled.")
                return
            
        # 2. Author Selection
        if not author_list:
            relevant_authors = get_authors_from_types(["Lecture", "Seminar", "Conference"])
            author_input = finalize_field("Author", "", relevant_authors, "Author", multi=True)
             # Safety Check: Ensure we have a list of strings
            if isinstance(author_input, str):
                author_list = [v.strip() for v in author_input.split(',') if v.strip()]
            else:
                 author_list = author_input
            
            author_list = [a.strip() for a in author_list if a and a.strip()]
            if not author_list:
                print("Author required.")
                return
                
        primary_author = author_list[0].replace("[[", "").replace("]]", "").strip()

        # 3. Title Selection
        if not title:
            title_suggestions = get_titles_by_author(primary_author, ["Lecture", "Seminar", "Conference"])
            if "" not in title_suggestions:
                title_suggestions.insert(0, "")
            title = finalize_field("Title", "", title_suggestions, "Title")
            if not title:
                print("Title required.")
                return

        # 4. Date
        if not args.date:
             # Use date_str (which might be from Zotero) as default
             default_date = date_str or datetime.now().strftime("%Y-%m-%d")
             input_date = input(f"Date [{default_date}]: ").strip()
             if input_date: date_str = input_date
             else: date_str = default_date

        # 5. Literature
        if not lit_val:
            print("\nSelect Source Literature (Optional, TAB for multi):")
            lit_map = get_literature_notes()
            if lit_map:
                selected_lit_labels = iterfzf(lit_map.keys(), multi=True, __extra__=["--height=40%", "--layout=reverse"])
                if selected_lit_labels:
                    if isinstance(selected_lit_labels, str): selected_lit_labels = [selected_lit_labels]
                    links = []
                    for label in selected_lit_labels:
                        data = lit_map.get(label)
                        if data: links.append(f"[[{data['title']}]]") 
                    if len(links) > 1:
                        lit_val = "\n" + "\n".join([f"  - {link}" for link in links])
                    elif links:
                        lit_val = f" {links[0]}"

        # 6. Tags
        if not final_tags:
            final_tags = select_tags()
    
    # Format tags
    tags_str = format_tags_for_frontmatter(final_tags)

    # 7. Final Review (Only if interactive)
    if interactive:
        # ... (keep existing review loop logic if needed, or skip for simplicity in refactor)
        # skipping review loop for CLI refactor brevity, assuming automation trusts inputs
        pass

    # Proceed with creation
    slug_title = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
    
    # Helper to clean author strings
    formatted_author_full = ", ".join([f"[[{a.replace('[[','').replace(']]','').strip()}]]" for a in author_list])
    author_name_string = " and ".join([a.replace('[[','').replace(']]','').strip() for a in author_list])
    primary_author_clean = author_list[0].replace("[[", "").replace("]]", "").strip()
    author_last = primary_author_clean.split(' ')[-1].strip()
    year = date_str.split('-')[0]
    
    # Extra fields for handnotes
    upstream = args.upstream or ""
    mentioned_thinkers = args.mentioned_thinkers or ""
    raw_files = args.raw or ""
    description = args.description or ""
    bibkey = args.bibkey or ""
    
    # Format list fields for ZK template (which expects comma-separated strings inside [])
    # user input: "[[Kant]], [[Hegel]]" -> passed as string
    # template: mentioned_thinkers: [ {{extra.mentioned_thinkers}} ]
    # We just need to ensure they are comma separated string.
    
    notebook_dir = ZK_ROOT
    
    targets_args = [
        "zk", "new", "sources", # Default group, we might move it later if output-dir is set
        "--print-path", 
        "--notebook-dir", notebook_dir,
        "--template", "lecture.md",
        "--extra", f"subtype={subtype.lower()}",
        "--extra", f"author_full={escape_zk_arg(formatted_author_full)}",
        "--extra", f"author_name_string={escape_zk_arg(author_name_string)}",
        "--extra", f"author_last={escape_zk_arg(sanitize_filename_part(author_last))}",
        "--extra", f"year={year}",
        "--extra", f"year_filename={sanitize_filename_part(year)}",
        "--extra", f"date={date_str}",
        "--extra", f"tags={escape_zk_arg(tags_str)}",
        "--extra", f"slug_title={slug_title}",
        "--extra", f"upstream={escape_zk_arg(upstream)}",
        "--extra", f"upstream={escape_zk_arg(upstream)}",
        "--extra", "mentioned_thinkers=", # Post-processed later
        "--extra", f"raw={escape_zk_arg(raw_files)}",
        "--extra", f"raw={escape_zk_arg(raw_files)}",
        "--extra", f"description={escape_zk_arg(description)}",
        "--extra", f"bibkey={escape_zk_arg(bibkey)}",
        "--title", title
    ]
    
    cmd = targets_args

    if args.dry_run:
        print(" ".join(cmd))
        return

    print("Creating note...")
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ZK_ROOT)
    
    if result.returncode == 0:
        # Check for created path
        match_created = re.search(r'Created: (.+)', result.stdout)
        path = match_created.group(1).strip() if match_created else result.stdout.strip()

        print(f"Created: {path}")
        
        try:
            with open(path, 'r') as f:
                lines = f.readlines()
            
            new_lines = []
            for line in lines:
                if line.startswith("subtype:"):
                    new_lines.append(f"subtype: {subtype.lower()}\n")
                elif line.startswith("literature:") and lit_val:
                    new_lines.append(f"literature: {lit_val}\n")
                elif line.startswith("mentioned_thinkers:"):
                    # Process mentioned_thinkers into a block list
                    if mentioned_thinkers:
                        # Split by comma
                        thinkers = [t.strip() for t in mentioned_thinkers.split(',') if t.strip()]
                        if thinkers:
                            new_lines.append("mentioned_thinkers:\n")
                            for thinker in thinkers:
                                # Clean brackets if present to normalize
                                clean_thinker = thinker.replace("[[", "").replace("]]", "")
                                # Form wikilink
                                link_str = f"[[{clean_thinker}]]"
                                
                                # Escape checks
                                # If it contains @, quote it to be safe
                                if "@" in link_str:
                                    new_lines.append(f'  - "{link_str}"\n')
                                else:
                                    new_lines.append(f"  - {link_str}\n")
                        else:
                             new_lines.append(line)
                    else:
                        new_lines.append(line)
                else:
                    new_lines.append(line)
            
            # Write updated content (subtype/literature fixes)
            with open(path, 'w') as f:
                f.writelines(new_lines)
                
            # If Output directory is specified and different from created path
            if args.output_dir:
                dest_dir = os.path.expanduser(args.output_dir)
                if not os.path.exists(dest_dir):
                    os.makedirs(dest_dir)
                filename = os.path.basename(path)
                dest_path = os.path.join(dest_dir, filename)
                os.rename(path, dest_path)
                path = dest_path
                print(f"Moved to: {path}")
                
            if not args.no_edit:
                subprocess.run([ZK_BINARY, "edit", path, "--notebook-dir", ZK_ROOT])
            
        except Exception as e:
            print(f"Error post-processing note: {e}")
            if args.dry_run: print(e)
    else:
        print("Error creating note:")
        print(result.stderr)

if __name__ == "__main__":
    main()
