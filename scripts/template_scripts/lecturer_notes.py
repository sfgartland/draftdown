"""
lecturer_notes.py — Template script to organize lecture, seminar, and conference notes by author.

Usage in markdown:
    <!--_start: lecturer_notes.py-->
    <!--_end-->
    
    Or with an explicit author name:
    <!--_start: lecturer_notes.py "Dan Zahavi"-->
    <!--_end-->

Finds all notes of subtype lecture, seminar, or conference mentioning the author.
Groups them by upstream course, then outputs a markdown list.
"""

import os
import json
import subprocess
from collections import defaultdict
from _lib import VAULT_ROOT, extract_aliases, extract_strings, extract_field_raw, ZK_BINARY

def render(*args: str, caller_filepath: str | None = None) -> str:
    # 1. Determine the author name and aliases
    author_name = None
    if args:
        author_name = " ".join(args)
    elif caller_filepath:
        base = os.path.basename(caller_filepath)
        author_name = os.path.splitext(base)[0]

    if not author_name:
        return "<!-- lecturer_notes.py: Could not determine author name -->"

    # Also parse aliases from the caller file if it exists
    search_names = [author_name]
    if caller_filepath:
        aliases = extract_aliases(caller_filepath)
        for a in aliases:
            if a not in search_names:
                search_names.append(a)

    # 2. Find matching notes using zk list for each name variation
    valid_subtypes = {"lecture", "seminar", "conference"}
    all_notes = {}  # Indexed by path to deduplicate
    
    for name in search_names:
        # Avoid literal [[ ]] blocks in zk's --match query, as it can be parsed as a regex char class
        cmd = [
            ZK_BINARY, "list",
            "--match", name, 
            "--format=json"
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=VAULT_ROOT)
            if result.stdout.strip():
                data = json.loads(result.stdout)
                for note in data:
                    all_notes[note.get("path")] = note
        except subprocess.CalledProcessError as e:
            return f"<!-- zk error: {e.stderr.strip()} -->"
        except json.JSONDecodeError:
            return "<!-- error parsing zk output -->"
        except FileNotFoundError:
            return "<!-- zk command not found -->"
            
    if not all_notes:
        return "*No relevant lectures or seminars found.*"

    # 3. Filter and group by course
    # groups["Course Name"] = [(title, path, date, status, description, created_date)...]
    groups = defaultdict(list)
    notes_count = 0
    
    for path, note in all_notes.items():
        raw_content = note.get("rawContent", "")
        extra = note.get("metadata", note.get("extra", {}))
        
        # We can extract subtype via simple regex from raw text
        subtype_matches = extract_field_raw(raw_content, "subtype")
        subtype = subtype_matches[0] if subtype_matches else extra.get("subtype", "")
            
        if subtype not in valid_subtypes:
            continue

        # Very strict verification using rawContent to avoid YAML dict parsing entirely
        authors_list = extract_field_raw(raw_content, "author", is_array=True)
        thinkers_list = extract_field_raw(raw_content, "mentioned_thinkers", is_array=True)
            
        combined_mentions = authors_list + thinkers_list
        is_relevant = False
        
        for mention in combined_mentions:
            clean_mention = mention.replace("[[", "").replace("]]", "").strip()
            if clean_mention in search_names:
                is_relevant = True
                break
                
        if not is_relevant:
            continue
            
        notes_count += 1
        
        # Safely extract and format upstream course from rawContent
        upstream_list = extract_field_raw(raw_content, "upstream", is_array=True)
        upstream = ", ".join(upstream_list) if upstream_list else ""
             
        course_name = "Uncategorized"
        if upstream:
            # Clean up [[Course Name]] if present
            course_name = upstream.replace("[[", "").replace("]]", "").strip()
            
        title = note.get("title", os.path.basename(path))
        date = extra.get("date", "")
        if isinstance(date, int):
            date = str(date)
        status = extra.get("status", "")
        
        # Robustly extract description from rawContent using new lib logic
        desc_list = extract_field_raw(raw_content, "description", is_array=False)
        description = desc_list[0] if desc_list else extra.get("description", "")
        
        created_raw = extra.get("created", "")
        
        display_date = date if date else created_raw
        
        groups[course_name].append({
            "title": title,
            "path": path,
            "date": display_date,
            "status": status,
            "description": description
        })
        
    if notes_count == 0:
        return "*No relevant lectures or seminars found.*"

    # 4. Format output
    lines = []
    
    sorted_courses = sorted(list(groups.keys()))
    if "Uncategorized" in sorted_courses and len(sorted_courses) > 1:
        sorted_courses.remove("Uncategorized")
        sorted_courses.append("Uncategorized")
        
    for course in sorted_courses:
        lines.append(f"### {course}")
        lines.append("")
        
        notes = groups[course]
        notes.sort(key=lambda x: str(x["date"]) if x["date"] else "", reverse=True)
        
        for n in notes:
            date_str = f" ({n['date']})" if n['date'] else ""
            status_str = f" | {n['status']}" if n['status'] else ""
            desc_str = f": {n['description']}" if n['description'] else ""
            
            lines.append(f"- [[{n['path']}|{n['title']}]]{date_str}{status_str}")
            if desc_str:
                lines.append(f"  > {n['description']}")
                
        lines.append("")
        
    return "\n".join(lines).strip()
