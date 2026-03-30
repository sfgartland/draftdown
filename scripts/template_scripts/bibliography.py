"""
bibliography.py — Template script to organize authored works by a person.

Usage in markdown:
    <!--_start: bibliography.py-->
    <!--_end-->
    
    Or with an explicit author name:
    <!--_start: bibliography.py "Karin de Boer"-->
    <!--_end-->

Finds all notes of type 'source' (and any subtypes like book, article, etc.) 
authored by the person. Groups them by year, and outputs a markdown list.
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
        return "bibliography.py: Could not determine author name"

    # Also parse aliases from the caller file if it exists
    search_names = [author_name]
    if caller_filepath:
        aliases = extract_aliases(caller_filepath)
        for a in aliases:
            if a not in search_names:
                search_names.append(a)

    # 2. Find matching notes using zk list for each name variation
    all_notes = {}  # Indexed by path to deduplicate
    
    for name in search_names:
        # Avoid literal [[ ]] blocks in zk's --match query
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
            return f"zk error: {e.stderr.strip()} -->"
        except json.JSONDecodeError:
            return "error parsing zk output"
        except FileNotFoundError:
            return "zk command not found"
            
    if not all_notes:
        return "*No authored works found.*"

    # 3. Filter and gather notes
    flat_notes = []
    
    for path, note in all_notes.items():
        raw_content = note.get("rawContent", "")
        extra = note.get("metadata", note.get("extra", {}))
        
        # Subtypes like "lecture" belong to lecturer_notes.py, we only want actual authored works here
        subtype_matches = extract_field_raw(raw_content, "subtype")
        subtype = subtype_matches[0] if subtype_matches else extra.get("subtype", "")
        
        if subtype in ["lecture", "seminar", "conference"]:
            continue

        # Very strict verification using rawContent
        authors_list = extract_field_raw(raw_content, "author")
            
        is_relevant = False
        for mention in authors_list:
            clean_mention = mention.replace("[[", "").replace("]]", "").strip()
            if clean_mention in search_names:
                is_relevant = True
                break
                
        if not is_relevant:
            continue
            
        # Extract year
        year_list = extract_field_raw(raw_content, "year")
        year = year_list[0] if year_list else extra.get("year", "Unknown Year")
        
        title = note.get("title", os.path.basename(path))
        
        flat_notes.append({
            "title": title,
            "path": path,
            "subtype": subtype,
            "year": str(year)
        })
        
    if not flat_notes:
        return "*No authored works found.*"

    # 4. Format output
    lines = []
    
    # Sort notes by year descending, then alphabetically by title
    flat_notes.sort(key=lambda x: (x["year"] if x["year"] != "Unknown Year" else "0000", x["title"]), reverse=True)
    
    for n in flat_notes:
        subtype_str = f" ({n['subtype'].capitalize()})" if n['subtype'] else ""
        year_str = f" ({n['year']})" if n['year'] != "Unknown Year" else ""
        lines.append(f"- [[{n['path']}|{n['title']}]]{subtype_str}{year_str}")
        
    return "\n".join(lines).strip()
