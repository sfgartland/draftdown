#!/usr/bin/env python3
import sys
import subprocess
import re
import os
from datetime import datetime

def run_command(cmd, color=False):
    env = os.environ.copy()
    if color:
        env["GIT_PAGER"] = "cat" # Ensure we get raw color if needed
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, env=env)
        return result.stdout
    except subprocess.CalledProcessError as e:
        return f"Error: {e.stderr}"

class Section:
    def __init__(self, level, title, start_line):
        self.level = level
        self.title = title
        self.start_line = start_line # 1-indexed
        self.end_line = None
        self.children = []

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

def find_section_for_line(section, target_line):
    found = None
    if section.start_line <= target_line <= section.end_line:
        found = section
        for child in section.children:
            child_found = find_section_for_line(child, target_line)
            if child_found:
                found = child_found
    return found

def main():
    if len(sys.argv) < 2:
        print("Usage: git_line_context.py <file_path> [line_number]")
        return
    
    file_path = sys.argv[1]
    line_num_str = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("HELIX_LINE", "1")
    try:
        target_line = int(line_num_str)
    except ValueError:
        target_line = 1

    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return

    with open(file_path, "r") as f:
        content = f.read()
    
    root = parse_markdown(content)
    target_section = find_section_for_line(root, target_line)

    print(f"--- Context: {os.path.basename(file_path)} (Line {target_line}) ---")
    
    # 1. Detailed history for the specific line
    line_history_cmd = ["git", "log", "-L", f"{target_line},{target_line}:{file_path}", "--oneline", "--no-patch"]
    line_history = run_command(line_history_cmd)
    
    if not line_history.startswith("Error"):
        history_lines = line_history.strip().splitlines()
        commit_count = len(history_lines)
        print(f"Line History: {commit_count} total commits have touched this exact line.")
        print("Recent 5 commits for this line:")
        for l in history_lines[:5]:
            print(f"  {l}")
    
    # 2. Blame for the current line
    blame = run_command(["git", "blame", "-L", f"{target_line},{target_line}", "--porcelain", file_path])
    if not blame.startswith("Error"):
        lines = blame.splitlines()
        commit_hash = lines[0].split()[0]
        author = ""
        date = ""
        summary = ""
        for l in lines:
            if l.startswith("author "): author = l[7:]
            if l.startswith("author-time "): date = datetime.fromtimestamp(int(l[12:])).strftime("%Y-%m-%d %H:%M")
            if l.startswith("summary "): summary = l[8:]
        
        print(f"\nLast Change to this Line: {commit_hash[:8]} | {date} | {author}")
        print(f"Commit Message: {summary}")
    
    if target_section and target_section.level > 0:
        print(f"\n--- Section: {target_section.title} ---")
        print("\nLatest Diff (via Delta):")
        
        # Determine the diff output
        diff_output = ""
        uncommitted = run_command(["git", "diff", "--unified=0", file_path, "--color=always"])
        # We need to filter the uncommitted diff for the section lines. 
        # But git diff -L is not available. 
        # For now, let's just show the last committed change using log -L which works perfectly.
        
        # Check for uncommitted in this file
        if uncommitted.strip() and not uncommitted.startswith("Error"):
             # If there's uncommitted, delta will handle it but we can't easily isolate the section without -L
             # So we show the last committed change for the section as the "gold standard" history
             pass
        
        last_change = run_command([
            "git", "log", "-L", f"{target_section.start_line},{target_section.end_line}:{file_path}",
            "-p", "--color=always", "-n", "1"
        ], color=True)
        
        if "diff --git" in last_change:
            diff_part = last_change[last_change.find("diff --git"):]
            # Pipe to delta for coloring
            p = subprocess.Popen(["delta", "--width", str(os.get_terminal_size().columns if sys.stdout.isatty() else 100)], 
                                 stdin=subprocess.PIPE, text=True)
            p.communicate(input=diff_part)
        else:
            print("(No diff found for this section)")
    else:
        print("\n(Not inside a specific section block)")

if __name__ == "__main__":
    main()
