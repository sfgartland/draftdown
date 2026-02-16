#!/usr/bin/env python3
import os
import subprocess
import re
from datetime import datetime
from iterfzf import iterfzf
from zk_utils import (
    ZK_ROOT, SOURCES_DIR, 
    get_zk_notes, select_tags, format_tags_for_frontmatter, 
    finalize_field, escape_zk_arg, sanitize_filename_part, format_wikilinks_for_frontmatter,
    format_author_string
)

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
    # 1. Subtype Selection
    print("Select Subtype:")
    subtypes = ["Lecture", "Seminar", "Conference"]
    subtype = iterfzf(subtypes, prompt="Type> ", __extra__=["--height=20%", "--layout=reverse"])
    if not subtype:
        print("Cancelled.")
        return
        
    # 2. Author Selection (First!)
    # Filter authors by subtype
    relevant_authors = get_authors_from_types(subtypes)
    author_list = finalize_field("Author", "", relevant_authors, "Author", multi=True)
    
    # Safety Check: Ensure we have a list of strings, not a single string
    if isinstance(author_list, str):
        author_list = [v.strip() for v in author_list.split(',') if v.strip()]
        
    # Ensure no empty strings in list
    author_list = [a.strip() for a in author_list if a and a.strip()]
    
    if not author_list:
        print("Author required.")
        return
        
    # author_list is now guaranteed to be a list of strings
    primary_author = author_list[0].replace("[[", "").replace("]]", "").strip()

    # 3. Title Selection (Filtered by Primary Author)
    # I will provide existing titles by this author/subtype as suggestions.
    title_suggestions = get_titles_by_author(primary_author, subtypes)
    if "" not in title_suggestions:
        title_suggestions.insert(0, "")
        
    title = finalize_field("Title", "", title_suggestions, "Title")
    
    if not title:
        print("Title required.")
        return

    # 4. Date (Default current)
    default_date = datetime.now().strftime("%Y-%m-%d")
    date_str = input(f"Date [{default_date}]: ").strip()
    if not date_str:
        date_str = default_date

    # 5. Literature (Source Note) Selection
    print("\nSelect Source Literature (Optional, TAB for multi):")
    lit_map = get_literature_notes()
    
    lit_val = ""
    if lit_map:
        selected_lit_labels = iterfzf(lit_map.keys(), multi=True, __extra__=["--height=40%", "--layout=reverse"])
        
        if selected_lit_labels:
            if isinstance(selected_lit_labels, str):
                selected_lit_labels = [selected_lit_labels]
            elif isinstance(selected_lit_labels, tuple):
                 # print-query not used here
                 pass

            links = []
            for label in selected_lit_labels:
                data = lit_map.get(label)
                if data:
                    links.append(f"[[{data['title']}]]") 
            
            if len(links) > 1:
                lit_val = "\n" + "\n".join([f"  - {link}" for link in links])
            elif links:
                lit_val = f" {links[0]}"

    # 6. Tags
    final_tags = select_tags()
    tags_str = format_tags_for_frontmatter(final_tags)

    # 7. Final Review/Edit Step
    while True:
        # Prepare display data
        formatted_author_full = ", ".join([f"[[{a.replace('[[','').replace(']]','').strip()}]]" for a in author_list])
        author_name_string = " and ".join([a.replace('[[','').replace(']]','').strip() for a in author_list])
        primary_author = author_list[0].replace("[[", "").replace("]]", "").strip()
        author_last = primary_author.split(' ')[-1].strip()
        year = date_str.split('-')[0]
        
        print("\n--- Review Note Details ---")
        print(f"1. Subtype:  {subtype}")
        print(f"2. Author:   {author_name_string}")
        print(f"3. Title:    {title}")
        print(f"4. Date:     {date_str}")
        print(f"5. Source:   {lit_val or 'None'}")
        print(f"6. Tags:     {tags_str}")
        print("\n[Enter] Proceed and Create  [C] Cancel  [1-6] Edit Field")
        
        choice = input("Choice [P]: ").strip().lower()
        if choice == 'p' or choice == '':
            break
        elif choice == 'c':
            print("Cancelled.")
            return
        elif choice == '1':
            subtype = iterfzf(["Lecture", "Seminar", "Conference"], query=subtype, __extra__=["--height=20%", "--layout=reverse"]) or subtype
        elif choice == '2':
            new_list = finalize_field("Author(s)", ", ".join(author_list), relevant_authors, "Author", multi=True)
            if new_list:
                author_list = [a.strip() for a in new_list if a and a.strip()]
        elif choice == '3':
            title = input(f"Title [{title}]: ").strip() or title
        elif choice == '4':
            date_str = input(f"Date [{date_str}]: ").strip() or date_str
        elif choice == '5':
             # Logic to re-select literature
             print("\nRe-select Source Literature (TAB for multi):")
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
                else:
                    lit_val = ""
             else:
                lit_val = ""
        elif choice == '6':
            final_tags = select_tags()
            tags_str = format_tags_for_frontmatter(final_tags)

    # Proceed with creation after review
    slug_title = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
    
    cmd = [
        "zk", "new", "sources",
        "--print-path", 
        "--notebook-dir", ZK_ROOT,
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
        "--title", title
    ]
    
    print("Creating note...")
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ZK_ROOT)
    
    if result.returncode == 0:
        path = result.stdout.strip()
        print(f"Created: {path}")
        
        try:
            with open(path, 'r') as f:
                lines = f.readlines()
            
            new_lines = []
            for line in lines:
                if line.startswith("subtype:"):
                    new_lines.append(f"subtype: {subtype.lower()}\n")
                elif line.startswith("literature:"):
                    new_lines.append(f"literature: {lit_val}\n")
                else:
                    new_lines.append(line)
            
            with open(path, 'w') as f:
                f.writelines(new_lines)
                
            subprocess.run(["zk", "edit", path, "--notebook-dir", ZK_ROOT])
            
        except Exception as e:
            print(f"Error post-processing note: {e}")
    else:
        print("Error creating note:")
        print(result.stderr)

if __name__ == "__main__":
    main()
