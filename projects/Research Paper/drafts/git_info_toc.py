#!/usr/bin/env python3
import sys
import subprocess
import re
import os
from datetime import datetime

def run_command(cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return result.stdout
    except subprocess.CalledProcessError as e:
        return f"Error running {' '.join(cmd)}: {e.stderr}"

def strip_frontmatter(text):
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2], len(text.split("---", 2)[0]) + len(text.split("---", 2)[1]) + 6
    return text, 0

class Section:
    def __init__(self, level, title, start_line):
        self.level = level
        self.title = title
        self.start_line = start_line # 1-indexed
        self.end_line = None
        self.children = []
        self.last_modified = None
        self.last_author = None
        self.has_uncommitted = False
        self.diff_summary = ""

def parse_markdown(text):
    lines = text.splitlines()
    heading_re = re.compile(r"^(#+)\s+(.*?)(?:\s*\[\d+(?:/\d+)?\])?$")
    
    root = Section(0, "Root", 1)
    stack = [root]
    
    for i, line in enumerate(lines):
        match = heading_re.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            
            new_section = Section(level, title, i + 1)
            
            while len(stack) > 1 and stack[-1].level >= level:
                stack[-1].end_line = i
                stack.pop()
            
            stack[-1].children.append(new_section)
            stack.append(new_section)
    
    for s in stack:
        s.end_line = len(lines)
        
    return root

def get_git_info(file_path, sections):
    # Get blame info
    blame_out = run_command(["git", "blame", "--porcelain", file_path])
    if blame_out.startswith("Error"):
        return
    
    line_commits = {}
    commit_data = {}
    
    lines = blame_out.splitlines()
    i = 0
    while i < len(lines):
        header = lines[i].split()
        if not header:
            i += 1
            continue
        commit_hash = header[0]
        final_line_num = int(header[2])
        
        if commit_hash not in commit_data:
            commit_data[commit_hash] = {}
            i += 1
            while i < len(lines) and not lines[i].startswith("\t"):
                meta = lines[i].split(None, 1)
                if len(meta) == 2:
                    commit_data[commit_hash][meta[0]] = meta[1]
                i += 1
        else:
            i += 1
            while i < len(lines) and not lines[i].startswith("\t"):
                i += 1
        
        line_commits[final_line_num] = commit_hash
        i += 1

    # Process sections
    def process_section(section):
        relevant_commits = []
        section.max_timestamp = 0
        for l in range(section.start_line, section.end_line + 1):
            if l in line_commits:
                h = line_commits[l]
                if h == "0000000000000000000000000000000000000000":
                    section.has_uncommitted = True
                else:
                    relevant_commits.append(h)
        
        if relevant_commits:
            dates = []
            for h in relevant_commits:
                time_str = commit_data[h].get("author-time")
                if time_str:
                    dates.append(int(time_str))
            
            if dates:
                section.max_timestamp = max(dates)
                section.last_modified = datetime.fromtimestamp(section.max_timestamp).strftime("%Y-%m-%d %H:%M")
                for h in relevant_commits:
                    if commit_data[h].get("author-time") == str(section.max_timestamp):
                        section.last_author = commit_data[h].get("author")
                        break

        for child in section.children:
            process_section(child)

    process_section(sections)

def print_git_toc(section, level=0):
    if section.level > 0:
        indent = "  " * (section.level - 1)
        status = ""
        if section.has_uncommitted:
            status = " [UNCOMMITTED]"
        
        date_str = section.last_modified if section.last_modified else "Unknown"
        author_str = f" by {section.last_author}" if section.last_author else ""
        
        print(f"{indent}- {section.title} ({date_str}{author_str}){status}")
    
    for child in section.children:
        print_git_toc(child, level + 1)

def get_section_diff(file_path, section, compare_to="HEAD"):
    # git diff -L <start>,<end>:<file>
    # Note: -L is line-based.
    # We want word-diff too.
    cmd = ["git", "diff", "--word-diff=plain", f"-L {section.start_line},{section.end_line}:{file_path}", compare_to]
    # Actually, git diff -L doesn't work well with word-diff in some versions or is tricky.
    # Alternative: use sed to extract the lines and diff them? No, git diff is better.
    # Let's try: git diff --word-diff=plain --unified=0 HEAD -- <file> and filter by hunk line numbers.
    
    # Simpler: git diff --word-diff=plain HEAD -- <file> | ...
    # But let's use the -L if possible.
    out = run_command(["git", "diff", "--word-diff=plain", "--unified=0", f"-L{section.start_line},{section.end_line}", compare_to, file_path])
    return out

def find_all_sections(section, results):
    if section.level > 0:
        results.append(section)
    for child in section.children:
        find_all_sections(child, results)

def main():
    if len(sys.argv) < 2:
        print("Usage: git_info_toc.py <file_path>")
        return
    
    file_path = sys.argv[1]
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return

    with open(file_path, "r") as f:
        content = f.read()
    
    root = parse_markdown(content)
    get_git_info(file_path, root)
    
    print(f"Git Summary for {os.path.basename(file_path)}:")
    print("-" * 40)
    print_git_toc(root)
    
    all_sections = []
    find_all_sections(root, all_sections)
    
    uncommitted_sections = [s for s in all_sections if s.has_uncommitted]
    
    if uncommitted_sections:
        print("\n[!] Uncommitted Changes in Sections:")
        # Get full diff once and filter it
        full_diff = run_command(["git", "diff", "--word-diff=plain", "--unified=0", file_path])
        
        for s in uncommitted_sections:
            print(f"\n--- {s.title} (Lines {s.start_line}-{s.end_line}) ---")
            # Simple heuristic: if the section title or some context is in the diff, show it?
            # Better: just show the full diff for now if it's not too long, 
            # or try to grep for the lines if possible.
            # Actually, without -L in diff, it's hard to be precise without parsing.
            # Let's just show the full word-diff if there are uncommitted changes.
            print(full_diff)
            break # Just show once to avoid repetition if multiple sections are flagged
    else:
        # Show most recently modified section's last change
        print("\nNo uncommitted changes.")
        if all_sections:
            most_recent = max(all_sections, key=lambda s: s.max_timestamp if s.max_timestamp else 0)
            print(f"Showing last changes in section: {most_recent.title}")
            print(f"(Last modified: {most_recent.last_modified})")
            print(f"\n--- {most_recent.title} ---")
            # Use git log -L which works!
            diff = run_command(["git", "log", "-L", f"{most_recent.start_line},{most_recent.end_line}:{file_path}", "-p", "--word-diff=plain", "-n", "1"])
            print(diff)


if __name__ == "__main__":
    main()
