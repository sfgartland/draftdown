import os
import json
import argparse
import subprocess
from datetime import datetime
from collections import defaultdict

from _lib import VAULT_ROOT, extract_field_raw, ZK_BINARY

def render(*args: str, caller_filepath: str | None = None) -> str:
    parser = argparse.ArgumentParser(prog="recent", description="List recent notes.", add_help=False)
    parser.add_argument("-n", "--limit", type=int, default=10, help="Number of files to return")
    parser.add_argument("--sort-by", type=str, default="modified", help="Field to sort by (modified, created, date)")
    parser.add_argument("--order", type=str, choices=["desc", "asc"], default="desc", help="Sort order")
    parser.add_argument("--author", type=str, help="Filter by author/lecturer name")
    parser.add_argument("--lecturer", type=str, help="Filter by lecturer (alias for --author)")
    parser.add_argument("-t", "--tag", action="append", help="Filter by tags (can be specified multiple times, or comma-separated)")
    parser.add_argument("--subtype", type=str, help="Filter by subtype")
    parser.add_argument("--course", type=str, help="Filter by upstream course")
    parser.add_argument("--match", type=str, help="Text to search for")
    parser.add_argument("--path", type=str, help="Path to search within")
    parser.add_argument("--exclude", type=str, help="Path to exclude")
    
    try:
        parsed_args = parser.parse_args(args)
    except SystemExit:
        return "<!-- recent.py: invalid arguments -->"

    cmd = [ZK_BINARY, "list", "--format=json"]
    if parsed_args.path:
        cmd.append(parsed_args.path)
    if parsed_args.exclude:
        cmd.extend(["--exclude", parsed_args.exclude])
    if parsed_args.tag:
        for t in parsed_args.tag:
            cmd.extend(["--tag", t])
    if parsed_args.match:
        cmd.extend(["--match", parsed_args.match])
        
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=VAULT_ROOT)
        data = json.loads(result.stdout) if result.stdout.strip() else []
    except subprocess.CalledProcessError as e:
        return f"<!-- zk error: {e.stderr.strip()} -->"
    except Exception as e:
        return f"<!-- error running zk: {e} -->"

    # Filter by python
    filtered_notes = []
    author_filter = parsed_args.author or parsed_args.lecturer
    
    for note in data:
        raw_content = note.get("rawContent", "")
        extra = note.get("metadata", note.get("extra", {}))
        
        # Subtype filter
        if parsed_args.subtype:
            subtype_matches = extract_field_raw(raw_content, "subtype", is_array=False)
            subtype = subtype_matches[0] if subtype_matches else extra.get("subtype", "")
            if parsed_args.subtype.lower() != str(subtype).lower():
                continue
                
        # Author filter
        if author_filter:
            authors_list = extract_field_raw(raw_content, "author", is_array=True)
            thinkers_list = extract_field_raw(raw_content, "mentioned_thinkers", is_array=True)
            combined = [c.replace("[[", "").replace("]]", "").strip().lower() for c in authors_list + thinkers_list]
            if author_filter.lower() not in combined:
                continue

        # Course filter
        if parsed_args.course:
            upstream_list = extract_field_raw(raw_content, "upstream", is_array=True)
            courses = [c.replace("[[", "").replace("]]", "").strip().lower() for c in upstream_list]
            if parsed_args.course.lower() not in courses:
                continue

        filtered_notes.append(note)

    # Sort
    def sort_key(note):
        extra = note.get("metadata", note.get("extra", {}))
        
        if parsed_args.sort_by == "created":
            val = extra.get("created", note.get("created", ""))
        elif parsed_args.sort_by == "date":
            # first check 'date' field, then fallback to modified/created
            val = extra.get("date", extra.get("created", ""))
        else: # modified
            val = extra.get("modified", note.get("modified", ""))
            
        return str(val) if val else ""

    filtered_notes.sort(key=sort_key, reverse=(parsed_args.order == "desc"))
    
    # Limit
    if parsed_args.limit > 0:
        filtered_notes = filtered_notes[:parsed_args.limit]

    if not filtered_notes:
        return "*No recent notes found matching the criteria.*"

    # Format
    lines = []
    for n in filtered_notes:
        path = n.get("path")
        title = n.get("title", os.path.basename(path))
        raw_content = n.get("rawContent", "")
        extra = n.get("metadata", n.get("extra", {}))
        
        # Get date for display
        disp_date = ""
        if parsed_args.sort_by == "date":
            disp_date = extra.get("date", "")
        elif parsed_args.sort_by == "created":
            disp_date = extra.get("created", n.get("created", ""))
        else:
            disp_date = extra.get("modified", n.get("modified", ""))
            
        # Truncate ISO timestamp to YYYY-MM-DD
        if disp_date and isinstance(disp_date, str) and len(disp_date) >= 10:
            disp_date = disp_date[:10]
            
        date_str = f" ({disp_date})" if disp_date else ""
        
        # Extract subtype
        subtype_matches = extract_field_raw(raw_content, "subtype", is_array=False)
        subtype = subtype_matches[0] if subtype_matches else extra.get("subtype", "")
        subtype = str(subtype).lower() if subtype else ""
        
        # Get authors
        authors_list = extract_field_raw(raw_content, "author", is_array=True)
        if not authors_list and extra.get("author"):
            auth_val = extra.get("author")
            if isinstance(auth_val, list):
                authors_list = [str(a) for a in auth_val]
            else:
                authors_list = [str(auth_val)]
                
        author_str = ""
        if authors_list:
            authors_clean = [a.replace("[[", "").replace("]]", "").strip() for a in authors_list]
            if len(authors_clean) > 2:
                author_str = f" (by {authors_clean[0]} et al.)"
            elif len(authors_clean) == 2:
                author_str = f" (by {authors_clean[0]} & {authors_clean[1]})"
            elif authors_clean:
                author_str = f" (by {authors_clean[0]})"
                
        # Get course for lectures
        course_str = ""
        if subtype in ["lecture", "seminar", "conference"]:
            course_list = extract_field_raw(raw_content, "upstream", is_array=True)
            if course_list:
                course_clean = course_list[0].replace("[[", "").replace("]]", "").strip()
                course_str = f" [{course_clean}]"
                
        # Formatting distinction based on subtype
        if subtype in ["lecture", "seminar", "conference"]:
            lines.append(f"- [[{path}|{title}]]{author_str}{course_str}{date_str}")
        else:
            lines.append(f"- [[{path}|{title}]]{author_str}{date_str}")

    return "\n".join(lines).strip()
