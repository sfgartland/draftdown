#!/usr/bin/env python3
import os
import subprocess
import json
import re
from iterfzf import iterfzf
# Import shared utilities
from zk_utils import ZK_ROOT, SOURCES_DIR, ZK_BINARY, get_zk_notes, escape_zk_arg, sanitize_filename_part

AUTHORS_DIR = os.path.join(SOURCES_DIR, "authors")

def get_zk_authors():
    """
    Extract authors from two sources:
    1. 'author' or 'authors' metadata fields in 'sources' notes (looking for [[Name]]).
    2. Existing notes in 'sources/authors' (using their titles).
    """
    authors = set()

    # 1. Scan 'sources' directory for linked authors in frontmatter using zk list
    print(f"Scanning '{SOURCES_DIR}' for author links...", end="", flush=True)
    try:
        # Use absolute path to sources
        cmd = [
            "zk", "list", 
            os.path.abspath(SOURCES_DIR),
            "--format", "{{metadata.author}} | {{metadata.authors}}",
            "--notebook-dir", ZK_ROOT
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                if "|" not in line: continue
                # Split and filter nulls/empty
                for val in [p.strip() for p in line.split("|")]:
                    if not val or val == "null": continue
                    
                    # Extract authors (handles [[Name]] or plain Name)
                    matches = re.findall(r'\[\[(.*?)\]\]', val)
                    if matches:
                        for m in matches:
                            authors.add(m.strip())
                    else:
                        authors.add(val.strip())
    except Exception as e:
        print(f"\nError scanning sources: {e}")
        
    # 2. Scan 'sources/authors' for existing author notes
    print(f" Scanning '{AUTHORS_DIR}'...", end="", flush=True)
    try:
        # Use zk list on the authors directory with absolute path
        cmd = [
            "zk", "list", 
            os.path.abspath(AUTHORS_DIR),
            "--format", "{{metadata.title}}",
            "--notebook-dir", ZK_ROOT
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                title = line.strip()
                if title and title != "null":
                    authors.add(title)
            
    except Exception as e:
        print(f"\nError scanning authors: {e}")
        
    print(f" Done. Found {len(authors)} unique authors.")
    return sorted(list(authors))

def open_author_note(path):
    print(f"Opening existing note: {path}")
    subprocess.run([ZK_BINARY, "edit", path, "--notebook-dir", ZK_ROOT])

def create_author_note(name):
    print(f"Creating new author note: {name}")
    try:
        subprocess.run([
            "zk", "new", "sources/authors",
            "--template", "author.md",
            "--title", name,
            "--extra", f"author={escape_zk_arg(sanitize_filename_part(name))}"
        ], cwd=ZK_ROOT)
    except Exception as e:
        print(f"Error creating note: {e}")

import argparse

def main():
    parser = argparse.ArgumentParser(description="Manage author notes.")
    parser.add_argument("--name", help="Author name to create/open directly")
    args = parser.parse_args()

    if args.name:
        target_author = args.name.strip()
    else:
        # 1. Get List
        authors = get_zk_authors()
        
        # 2. Fuzzy Selection
        # iterfzf crashes on empty list, so we provide a placeholder if needed
        # user can still type a new name via print-query
        fzf_list = authors if authors else ["Type a new author name..."]
        
        # We use print_query=True to allow the user to type a NEW name that isn't in the list
        # expecting (query, selection) tuple return
        selection = iterfzf(fzf_list, 
                            print_query=True,
                            __extra__=[
                                "--header", "Select an author or type a new name (ENTER to confirm)",
                                "--layout=reverse", 
                                "--height=40%",
                                "--border"
                            ])
        print(selection) if os.environ.get("DEBUG") else None
        
        # Check for cancellation
        if not selection or selection == (None, None):
            print("Cancelled.")
            return
    
        # iterfzf with --print-query returns a tuple: (query, selected_line)
        target_author = ""
        if isinstance(selection, tuple):
            query, match = selection
            # If match is the placeholder, ignore it and use query
            if match == "Type a new author name..." and not authors:
                 target_author = query
            else:
                 target_author = match if match else query
        else:
            # Fallback
            target_author = str(selection)
            if target_author == "Type a new author name..." and not authors:
                target_author = "" 
                pass

    target_author = target_author.strip()
    if not target_author:
        print("No author selected.")
        return

    print(f"Selected: '{target_author}'")

    # 3. Open or Create
    # Check if this author note already exists matching the title exactly
    # We filter specifically in sources/authors
    existing_path = None
    
    try:
        # Search for exact title match in sources/authors
        # We accept partial match from zk but verify exact title in python
        candidates = get_zk_notes(AUTHORS_DIR, match=target_author)
        for c in candidates:
            if c.get('title') == target_author:
                existing_path = c.get('path')
                break
    except Exception as e:
        print(f"Error checking for existing note: {e}")

    if existing_path:
        # If running via CLI flag, maybe we just want to ensure it exists?
        # But if it exists, opening it is the default behavior.
        # If used in automation, we probably just want to ensure it's there.
        # The prompt said "so that my process handout script can use it to create notes".
        # If it exists, nauthor probably shouldn't open editor if called non-interactively?
        # But for now, let's keep it simple. If --name is passed, we might assume
        if args.name:
            print(f"Author note already exists: {existing_path}")
        else:
            open_author_note(existing_path)
    else:
        create_author_note(target_author)

if __name__ == "__main__":
    main()
