import os
import subprocess
import argparse
from datetime import datetime
from zk_utils import (
    ZK_ROOT, SOURCES_DIR, ZK_BINARY,
    get_zk_notes, extract_metadata_from_notes, finalize_field, 
    select_tags, format_tags_for_frontmatter, escape_zk_arg,
    sanitize_filename_part, format_wikilinks_for_frontmatter,
    slugify
)

def get_metadata_values(notes, field):
    """Robustly extract unique values for a specific metadata field from a list of notes."""
    values = set()
    for note in notes:
        # Check top-level and metadata dict
        val = note.get(field) or note.get('metadata', {}).get(field)
        if val:
            if isinstance(val, list):
                # Flatten potential nested lists (e.g. [[["Thinker"]]] from zk wiki-link parsing)
                def flatten(l):
                    for el in l:
                        if isinstance(el, list):
                            yield from flatten(el)
                        else:
                            yield el
                for v in flatten(val):
                    v_str = str(v).strip('[] ') # Strip wiki-link brackets if present
                    if v_str:
                        values.add(v_str)
            else:
                v_str = str(val).strip('[] ')
                if v_str:
                    values.add(v_str)
    return sorted(list(values))

def main():
    parser = argparse.ArgumentParser(description="Create a new reading circle note.")
    parser.add_argument("--group", help="Reading group name")
    parser.add_argument("--date", help="Date (YYYY-MM-DD)")
    parser.add_argument("--title", help="Note title")
    parser.add_argument("--thinkers", help="Comma-separated list of mentioned thinkers")
    parser.add_argument("--tags", help="Comma-separated list of tags")
    parser.add_argument("--description", help="Description")
    args = parser.parse_args()

    print("📖 Reading Circle Note Wizard\n")

    # Fetch existing reading circle notes for suggestions
    # We look for subtype:reading-circle in frontmatter
    all_notes = get_zk_notes(notebook_dir=SOURCES_DIR)
    reading_notes = [n for n in all_notes 
                    if n.get('subtype') == 'reading-circle' or 
                       n.get('metadata', {}).get('subtype') == 'reading-circle']

    existing_groups = get_metadata_values(reading_notes, 'author')
    existing_thinkers = get_metadata_values(reading_notes, 'mentioned_thinkers')
    
    # 1. Reading Group (Author)
    final_group = finalize_field("Reading Group", args.group or "", existing_groups, "Group")
    
    # 2. Date
    default_date = args.date or datetime.now().strftime("%Y-%m-%d")
    final_date = finalize_field("Date", default_date, [], "Date")
    
    # 3. Title
    # Default title: "Group reading circle" if group is set
    default_title = f"{final_group} reading circle" if final_group else "Reading circle"
    final_title = finalize_field("Title", args.title or default_title, [], "Title")
    
    # 4. Thinkers
    if args.thinkers:
        thinkers_list = [t.strip() for t in args.thinkers.split(',')]
    else:
        thinkers_list = finalize_field("Mentioned Thinkers", "", existing_thinkers, "Thinkers", multi=True)
    
    # 5. Description
    final_description = finalize_field("Description", args.description or "", [], "Desc")
    
    # 6. Tags
    if args.tags:
        final_tags = [t.strip() for t in args.tags.split(',')]
    else:
        final_tags = select_tags()
    
    # Formatting for ZK
    tags_str = format_tags_for_frontmatter(final_tags)
    thinkers_str = format_wikilinks_for_frontmatter(thinkers_list)
    
    # Filename parts
    # For reading circles, we use the primary group as author_last for the @Author-Year-Slug pattern
    author_last = sanitize_filename_part(final_group.replace('Reading Group', '').replace('Reading Circle', '').strip())
    if not author_last:
        author_last = "ReadingCircle"
        
    year_filename = sanitize_filename_part(final_date[:4])
    slug_title = slugify(final_title)

    # Note creation
    # Format author_name_string for the lecture template heading
    author_name_string = final_group.replace("[[", "").replace("]]", "").strip()

    try:
        cmd = [
            ZK_BINARY, "new", "sources",
            "--print-path",
            "--no-input",
            "--notebook-dir", ZK_ROOT,
            "--template", "lecture.md",
            "--extra", f"subtype=reading-circle",
            "--extra", f"author_full={escape_zk_arg(final_group)}",
            "--extra", f"author_name_string={escape_zk_arg(author_name_string)}",
            "--extra", f"author_last={escape_zk_arg(author_last)}",
            "--extra", f"date={escape_zk_arg(final_date)}",
            "--extra", f"year={escape_zk_arg(year_filename)}",
            "--extra", f"year_filename={escape_zk_arg(year_filename)}",
            "--extra", f"tags={escape_zk_arg(tags_str)}",
            "--extra", "mentioned_thinkers=", # Post-processed later
            "--extra", f"description={escape_zk_arg(final_description)}",
            "--extra", f"slug_title={escape_zk_arg(slug_title)}",
            "--extra", f"bibkey=",
            "--extra", f"upstream=",
            "--extra", f"raw=",
            "-t", final_title
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=ZK_ROOT, check=True)
        
        # Check for created path
        import re
        match_created = re.search(r'Created: (.+)', result.stdout)
        path = match_created.group(1).strip() if match_created else result.stdout.strip()
        
        with open(path, 'r') as f:
            lines = f.readlines()
            
        new_lines = []
        for line in lines:
            if line.startswith("mentioned_thinkers:"):
                # Process mentioned_thinkers into a block list
                if thinkers_list:
                    new_lines.append("mentioned_thinkers:\n")
                    for thinker in thinkers_list:
                        clean_thinker = thinker.replace("[[", "").replace("]]", "")
                        link_str = f"[[{clean_thinker}]]"
                        if "@" in link_str:
                            new_lines.append(f'  - "{link_str}"\n')
                        else:
                            new_lines.append(f"  - {link_str}\n")
                else:
                    new_lines.append(line)
            else:
                new_lines.append(line)
                
        with open(path, 'w') as f:
            f.writelines(new_lines)

        print(f"\n✅ Created reading circle note: {final_title}")
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Error creating note:")
        print(e.stderr if hasattr(e, 'stderr') else e)

if __name__ == "__main__":
    main()
