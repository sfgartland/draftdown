#!/usr/bin/env python3
import os
import sys
import json
import re
import typer
import subprocess
from rich.console import Console
from rich.markdown import Markdown
from typing import Optional, List
from openai import OpenAI
import bibtexparser
from zk_utils import (
    ZK_ROOT,
    ZK_BINARY,
    format_wikilinks_for_frontmatter, 
    format_author_string, 
    escape_zk_arg, 
    sanitize_filename_part,
    normalize_authors
)

# --- Configuration ---
app = typer.Typer()
console = Console()
# ZK_ROOT imported from zk_utils; do not override it here
BIB_PATH = os.path.expanduser("~/ku_leuven_library.bib")

# Load config from .config/zllm.toml (built-in tomllib, Python 3.11+)
import tomllib as _tomllib
_CONFIG_FILE = os.path.join(ZK_ROOT, ".config", "zllm.toml")
try:
    with open(_CONFIG_FILE, "rb") as _f:
        _cfg = _tomllib.load(_f)
except FileNotFoundError:
    _cfg = {}

MODEL = _cfg.get("ai", {}).get("model", "google/gemini-2.0-flash-001")

# Load environment variables
from dotenv import load_dotenv
load_dotenv(os.path.join(ZK_ROOT, ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

client = None

def get_client():
    global client
    if client is None:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            console.print("[red]Error: OPENROUTER_API_KEY not found in environment.[/red]")
            sys.exit(1)
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key
        )
    return client



# --- Tools ---


# --- Helper Functions ---

def get_zk_help() -> str:
    """Dynamically fetches help text for zk and its subcommands."""
    help_text = "ZK CLI HELP:\n"
    try:
        # Main help
        help_text += subprocess.run([ZK_BINARY, "--help"], capture_output=True, text=True).stdout + "\n"
        # Subcommands help
        for cmd in ["new", "list", "edit", "tag"]:
            help_text += f"\n--- zk {cmd} ---\n"
            help_text += subprocess.run([ZK_BINARY, cmd, "--help"], capture_output=True, text=True).stdout + "\n"
    except Exception as e:
        help_text += f"Error fetching help: {e}"
    return help_text

# --- State Management ---
STATE_FILE = os.path.join(ZK_ROOT, ".config", "zllm_state.json")

def load_state() -> dict:
    """Loads the application state."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
                # console.print(f"[dim]Debug: Loaded state from {STATE_FILE}: {data}[/dim]")
                return data
        except Exception as e:
            console.print(f"[red]Error loading state: {e}[/red]")
            return {}
    # console.print(f"[dim]Debug: No state file at {STATE_FILE}[/dim]")
    return {}

def save_state(state: dict):
    """Saves the application state."""
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f)
        # console.print(f"[dim]Debug: Saved state to {STATE_FILE}: {state}[/dim]")
    except Exception as e:
        console.print(f"[red]Error saving state: {e}[/red]")

MEMORY_FILE = os.path.join(ZK_ROOT, ".config", "zllm_memory.md")

def load_memory() -> str:
    """Loads content from the memory file."""
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return f.read()
    return ""

def update_memory(content: str, mode: str = "append") -> str:
    """Updates the memory file. Mode can be 'append' or 'overwrite'."""
    try:
        if mode == "overwrite":
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                f.write(content)
            return "Memory overwritten."
        else:
            with open(MEMORY_FILE, "a", encoding="utf-8") as f:
                f.write("\n" + content)
            return "Memory appended."
    except Exception as e:
        return f"Error updating memory: {e}"

# --- Tools ---

def create_author_note(name: str) -> str:
    """Creates a new author note using nauthor.py."""
    try:
        cmd = ["python3", os.path.join(ZK_ROOT, "scripts/nauthor.py"), "--name", name]
        console.print(f"[dim]Running nauthor with name='{name}'...[/dim]")
        # Interactive allowed? The user said "Make sure the script can also use nauthor...".
        # nauthor with --name tries to open editor. verification step said "interactive allowed".
        # So we run it.
        subprocess.run(cmd, cwd=ZK_ROOT, check=True)
        return f"Author note process for '{name}' completed."
    except subprocess.CalledProcessError as e:
        return f"Error creating author note: {e}"
    except Exception as e:
        return f"Error: {e}"

def create_lecture_note(subtype: str, author: str, title: str, 
                       description: str = "", bibkey: str = "", 
                       tags: str = "", date: str = "", upstream: str = "") -> str:
    """Creates a new lecture/seminar note using nlecture.py."""
    try:
        cmd = ["python3", os.path.join(ZK_ROOT, "scripts/nlecture.py"), 
               "--subtype", subtype, 
               "--author", author, 
               "--title", title]
        
        if description: cmd.extend(["--description", description])
        if bibkey: cmd.extend(["--bibkey", bibkey])
        if tags: cmd.extend(["--tags", tags])
        if date: cmd.extend(["--date", date])
        if upstream: cmd.extend(["--upstream", upstream])
        
        # Force --no-edit to prevent hanging on interactive editor
        cmd.extend(["--no-edit"])
        
        console.print(f"[dim]Running nlecture for '{title}'...[/dim]")
        subprocess.run(cmd, cwd=ZK_ROOT, check=True)
        return f"Lecture note process for '{title}' completed."
    except subprocess.CalledProcessError as e:
        return f"Error creating lecture note: {e}"
    except Exception as e:
        return f"Error: {e}"

def create_literature_note(title: str, author: str, year: str, 
                          key: str = "", tags: str = "", 
                          shorttitle: str = "") -> str:
    """Creates a new literature note using zk new directly."""
    try:
        # Normalize and format authors
        authors_clean = normalize_authors(author)
        authors_list = [a.strip() for a in authors_clean.split(' and ')]
        
        formatted_author_full = format_wikilinks_for_frontmatter(authors_list)
        author_name_string = format_author_string(authors_list)
        
        # Extract last name for filename
        primary_author = authors_list[0]
        author_last = sanitize_filename_part(primary_author.split(' ')[-1].strip())
        
        # Prepare slug
        slug_base = shorttitle or title
        slug_title = re.sub(r'[^a-z0-9]+', '-', slug_base.lower()).strip('-')

        # Format tags
        if tags:
            tags_list = [t.strip() for t in tags.split(',')]
            tags_str = ", ".join([f'\\"#{t}\\"' for t in tags_list])
        else:
            tags_str = ""

        # Construct zk new command
        cmd = [
            ZK_BINARY, "new", "sources",
            "--no-input",
            "--notebook-dir", ZK_ROOT,
            "--template", "literature.md",
            "--extra", f"author_full={escape_zk_arg(formatted_author_full)}",
            "--extra", f"author_name_string={escape_zk_arg(author_name_string)}",
            "--extra", f"author_last={escape_zk_arg(author_last)}",
            "--extra", f"year={escape_zk_arg(year)}",
            "--extra", f"year_filename={escape_zk_arg(sanitize_filename_part(year))}",
            "--extra", f"key={escape_zk_arg(key)}",
            "--extra", f"slug_title={slug_title}",
            "--extra", f"tags={tags_str}",
            "-t", title
        ]
        
        console.print(f"[dim]Running zk new for '{title}'...[/dim]")
        
        result = subprocess.run(cmd, cwd=ZK_ROOT, capture_output=True, text=True)
        
        if result.returncode != 0:
            return f"Error creating literature note: {result.stderr}"
            
        return f"Literature note created successfully.\nOutput: {result.stdout}"
    except Exception as e:
        return f"Error: {e}"

def search_notes(query: str) -> str:
    """Searches ZK notes using `zk list` with a match query."""
    try:
        result = subprocess.run(
            [ZK_BINARY, "list", "--format", "json", "--match", query],
            capture_output=True, text=True, cwd=ZK_ROOT
        )
        if result.returncode != 0:
            return f"Error searching notes: {result.stderr}"
        
        notes = json.loads(result.stdout)
        # Limit results to avoid overwhelming context
        return json.dumps(notes[:10], indent=2)
    except Exception as e:
        return f"Exception during search: {e}"


def read_note(path_or_filename: str) -> str:
    """Reads a note's content. Can be a full path or just a filename."""
    path = path_or_filename
    if not os.path.isabs(path):
        # 1. Try relative to ZK_ROOT
        potential_path = os.path.join(ZK_ROOT, path)
        if os.path.exists(potential_path):
            path = potential_path
        else:
            # 2. Try exact match filename search (faster than generic match)
            # Check if it looks like a filename (ends with .md)
            query = path_or_filename
            if not query.endswith('.md'):
                 # If no extension, might be a title search, but let's try assuming it is a filename first
                 pass
            
            # Use 'exact' match strategy if possible, or just limit 1
            # zk list --match-strategy exact is not always available depending on version/config, 
            # but usually --match works fine.
            # Let's try to be specific.
            try:
                result = subprocess.run(
                    [ZK_BINARY, "list", "--format", "path", "--match", query, "--limit", "1"],
                    capture_output=True, text=True, cwd=ZK_ROOT
                )
                if result.returncode == 0 and result.stdout.strip():
                    path = os.path.join(ZK_ROOT, result.stdout.strip())
                else:
                    return f"Error: Could not find note '{path_or_filename}'"
            except Exception as e:
                return f"Error searching for note: {e}"

    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"

def open_note(path_or_filename: str) -> str:
    """Opens a note in the system default editor (via `zk edit`)."""
    # Resolve path logic same as read_note
    path = path_or_filename
    
    try:
        # If it's an absolute path within ZK_ROOT, make it relative for zk edit
        # zk edit handles relative paths more reliably as specific file targets
        if os.path.isabs(path):
            if path.startswith(ZK_ROOT):
                path = os.path.relpath(path, ZK_ROOT)
        else:
             # Assume it's a query or relative path
             potential_path = os.path.join(ZK_ROOT, path)
             if os.path.exists(potential_path):
                 # Already relative or confirmed relative to root
                 pass
             else:
                 # Search for it once to get an exact path if possible
                 # to avoid zk edit fuzzy finding 300+ files
                 result = subprocess.run(
                    [ZK_BINARY, "list", "--format", "path", "--match", path, "--limit", "1"],
                    capture_output=True, text=True, cwd=ZK_ROOT
                 )
                 if result.returncode == 0 and result.stdout.strip():
                     path = result.stdout.strip()

        cmd = [ZK_BINARY, "edit", "--limit", "1", path]
        
        console.print(f"[dim]Opening editor for '{path}'...[/dim]")
        subprocess.run(cmd, cwd=ZK_ROOT, check=True)
        return f"Opened '{path}' in editor. Editor closed."
    except subprocess.CalledProcessError as e:
        return f"Error opening note: {e}"
    except Exception as e:
        return f"Error: {e}"

def search_bibliography(query: str) -> str:
    """Searches the BibTeX library for entries matching the query using robust text search."""
    try:
        if not os.path.exists(BIB_PATH):
             return f"Error: Bibliography file not found at {BIB_PATH}"

        with open(BIB_PATH, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        
        # Split by entries (heuristic: lines starting with @)
        # This is more robust than bibtexparser for malformed files
        entries = []
        current_entry = []
        
        for line in content.splitlines():
            if line.strip().startswith('@'):
                if current_entry:
                    entries.append("\n".join(current_entry))
                current_entry = [line]
            else:
                current_entry.append(line)
        if current_entry:
            entries.append("\n".join(current_entry))
            
        results = []
        query_lower = query.lower()
        
        for entry in entries:
            if query_lower in entry.lower():
                # Clean up whitespace
                clean_entry = entry.strip()
                if clean_entry:
                    results.append(clean_entry)
                if len(results) >= 5: break
        
        if not results:
            return f"No bibliography entries found for '{query}'."
            
        return "\n\n".join(results)
    except Exception as e:
        return f"Error searching bibliography: {e}"

def get_schedule(days_range: int = 0) -> str:
    """
    Retrieves schedule information for a window of days relative to today.
    Positive `days_range` looks ahead (future).
    Negative `days_range` looks behind (past).
    0 = Today only.
    """
    import csv
    import datetime
    
    admin_dir = os.path.join(ZK_ROOT, "admin")
    schedule = []
    
    now = datetime.datetime.now()
    today = now.date()
    
    if days_range >= 0:
        start_date = today
        end_date = today + datetime.timedelta(days=days_range)
    else:
        start_date = today + datetime.timedelta(days=days_range) # days_range is negative
        end_date = today
        
    # 1. Parse CSV (Fall 25)
    csv_file = os.path.join(admin_dir, "schedule-fall-25.csv")
    if os.path.exists(csv_file):
        try:
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if not row.get('Begin date'): continue
                    try:
                        b_date = datetime.datetime.strptime(row['Begin date'], "%d-%m-%Y").date()
                        if start_date <= b_date <= end_date:
                            s = f"{row['Begin date']} {row['Begin time']} - {row['End time']}: {row['OLA']} ({row['Room']})"
                            schedule.append((b_date, row['Begin time'], s))
                    except ValueError:
                        continue
        except Exception as e:
            console.print(f"[red]Error parsing CSV schedule: {e}[/red]")

    # 2. Parse ICS (Spring 26)
    ics_file = os.path.join(admin_dir, "schedule-spring-26.ics")
    if os.path.exists(ics_file):
        try:
            with open(ics_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            import re
            events = re.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', content, re.DOTALL)
            for ev in events:
                dtstart_m = re.search(r'DTSTART:(\d{8}T\d{6}Z)', ev)
                summary_m = re.search(r'SUMMARY:(.*?)(?:\n\s+(.*?))?(?=\n[A-Z]+:)', ev, re.DOTALL)
                location_m = re.search(r'LOCATION:(.*?)(?:\n\s+(.*?))?(?=\n[A-Z]+:)', ev, re.DOTALL)
                
                if dtstart_m:
                    dt_str = dtstart_m.group(1)
                    dt = datetime.datetime.strptime(dt_str, "%Y%m%dT%H%M%SZ")
                    event_date = dt.date()
                    
                    if start_date <= event_date <= end_date:
                        time_str = dt.strftime("%H:%M")
                        
                        summary = summary_m.group(1).replace('\\,', ',').strip() if summary_m else "Unknown Event"
                        if summary_m and summary_m.group(2): 
                             summary += summary_m.group(2).replace('\\,', ',').strip()
                        summary = summary.replace('\n', '')

                        location = location_m.group(1).replace('\\,', ',').strip() if location_m else ""
                        
                        s = f"{event_date} {time_str}: {summary} ({location})"
                        schedule.append((event_date, time_str, s))
                        
        except Exception as e:
            console.print(f"[red]Error parsing ICS schedule: {e}[/red]")
            
    schedule.sort(key=lambda x: (x[0], x[1]))
    
    if not schedule:
        return f"No events found in schedule between {start_date} and {end_date}."
    
    return "\n".join([item[2] for item in schedule])


def add_note_content(path_or_filename: str, content: str) -> str:
    """Appends content to a note. Use this to fill in details after creating a note."""
    try:
        path = path_or_filename
        if not os.path.isabs(path):
            potential_path = os.path.join(ZK_ROOT, path)
            if os.path.exists(potential_path):
                path = potential_path
            else:
                # Try finding it
                result = subprocess.run(
                    [ZK_BINARY, "list", "--format", "path", "--match", path, "--limit", "1"],
                    capture_output=True, text=True, cwd=ZK_ROOT
                )
                if result.returncode == 0 and result.stdout.strip():
                    path = os.path.join(ZK_ROOT, result.stdout.strip())
                else:
                    return f"Error: Could not find note '{path_or_filename}'"
        
        # Security check: Ensure path is within ZK_ROOT
        if not os.path.abspath(path).startswith(os.path.abspath(ZK_ROOT)):
            return "Error: Cannot write outside of Zettelkasten root."
            
        with open(path, "a", encoding="utf-8") as f:
            # Ensure we start on a new line if needed
            f.write("\n" + content)
            
        return f"Appended content to '{path}'."
    except Exception as e:
        return f"Error writing to note: {e}"

def run_restricted_command(cmd: str, content: str = None) -> str:
    """Runs a restricted set of shell commands (only `zk` commands allowed)."""
    # Safety Check 1: Must start with zk
    if not cmd.strip().startswith("zk "):
        return "Error: Only `zk` commands are allowed."
    
    # Safety Check 2: Ban shell injection characters
    banned_chars = [">", "|", "&", ";", "$", "`"]
    for char in banned_chars:
        if char in cmd:
            return f"Error: shell character '{char}' is banned for safety."

    # Safety Check 3: Ban interactive/blocking commands
    # zk edit, zk index (slow), interactive flags
    forbidden_substrings = ["zk edit", "interactive", "nano", "vim", "nvim", "less", "more"]
    # If content is provided, we allow 'interactive' flag because we handle it programmatically via stdin
    if content:
        forbidden_substrings = ["zk edit", "nano", "vim", "nvim", "less", "more"]

    for bad in forbidden_substrings:
        if bad in cmd:
             return f"Error: Command '{bad}' is forbidden (interactive/blocking)."

    try:
        import shlex
        args = shlex.split(cmd)
        
        if args[0] not in ["zk", ZK_BINARY]:
             return f"Error: Command must start with 'zk' or {ZK_BINARY}"

        if len(args) > 1 and args[1] == "new":
            # Reconstruct args to put critical flags early
            new_args = [args[0], args[1]]
            
            # Critical flags for automation/scripting
            if "--print-path" not in args and "-p" not in args:
                new_args.append("--print-path")
            
            if content and "--interactive" not in args and "-i" not in args:
                new_args.append("--interactive")
            
            # Add remaining args
            for a in args[2:]:
                new_args.append(a)
            args = new_args

        # Log for debugging (User sees this in terminal)
        console.print(f"[dim]Executing: {' '.join(args)} (with content: {bool(content)})[/dim]")

        result = subprocess.run(args, capture_output=True, text=True, input=content if content else None, cwd=ZK_ROOT)
        
        # Log result for debugging
        if result.returncode != 0:
            console.print(f"[red]Command failed with code {result.returncode}[/red]")
            console.print(f"[red]Stderr: {result.stderr}[/red]")
            return f"Command failed (code {result.returncode}): {result.stderr}"
        
        return result.stdout
    except Exception as e:
        return f"Error executing command: {e}"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_notes",
            "description": "Searches the Zettelkasten for notes matching a query. Returns JSON metadata.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query (e.g. 'Heidegger', 'Python', 'tag:philosophy')"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_note",
            "description": "Reads the content of a specific note.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path_or_filename": {"type": "string", "description": "The path or filename of the note to read."}
                },
                "required": ["path_or_filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_note",
            "description": "Opens a note in the user's editor (interactive). Use this when the user asks to see or edit a note.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path_or_filename": {"type": "string", "description": "The path or filename of the note to open."}
                },
                "required": ["path_or_filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_bibliography",
            "description": "Searches the Zotero BibTeX library.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query for the bibliography."}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_restricted_command",
            "description": "Runs any `zk` command. Use this for `new`, `list`, `tag`, etc. To create a note with content, pass `cmd='zk new ...'` and `content='...'`.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cmd": {"type": "string", "description": "The full `zk` command to run (e.g. `zk new --title 'My Note'`)."},
                    "content": {"type": "string", "description": "Optional content to pipe into the command (stdin). Use with `zk new` to populate the note initial content."}
                },
                "required": ["cmd"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_memory",
            "description": "Updates the valid memory file. Use this to store useful patterns, flags, or user preferences.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "The content to store."},
                    "mode": {"type": "string", "enum": ["append", "overwrite"], "description": "Mode: 'append' to add to existing memory, 'overwrite' to replace it."}
                },
                "required": ["content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_author_note",
            "description": "Creates a new author note using nauthor.py. Interactive (opens editor).",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "The author's name."}
                },
                "required": ["name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_lecture_note",
            "description": "Creates a new lecture/seminar note using nlecture.py.",
            "parameters": {
                "type": "object",
                "properties": {
                    "subtype": {"type": "string", "enum": ["Lecture", "Seminar", "Conference"], "description": "Type of note."},
                    "author": {"type": "string", "description": "Author name(s)."},
                    "title": {"type": "string", "description": "Title of the note."},
                    "description": {"type": "string", "description": "Short description."},
                    "bibkey": {"type": "string", "description": "Citation key."},
                    "tags": {"type": "string", "description": "Comma-separated tags."},
                    "date": {"type": "string", "description": "Date (YYYY-MM-DD)."},
                    "upstream": {"type": "string", "description": "Upstream course/event (as a wikilink like [[Course Name]])."}
                },
                "required": ["subtype", "author", "title"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_literature_note",
            "description": "Creates a new literature note using nlit.py. Use this for books, papers, articles.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Title of the work."},
                    "author": {"type": "string", "description": "Author name(s)."},
                    "year": {"type": "string", "description": "Year of publication."},
                    "key": {"type": "string", "description": "Citation key (optional)."},
                    "tags": {"type": "string", "description": "Comma-separated tags (optional)."},
                    "shorttitle": {"type": "string", "description": "Short title for filename slug (optional)."}
                },
                "required": ["title", "author", "year"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "add_note_content",
            "description": "Appends content to a note. Use this to fill in details (e.g. course overview, reading list) after creating a note with `zk new`.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path_or_filename": {"type": "string", "description": "The path or filename of the note."},
                    "content": {"type": "string", "description": "The content to append (Markdown)."}
                },
                "required": ["path_or_filename", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_schedule",
            "description": "Retrieves schedule for a window of days relative to today. Use negative values for past events.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days_range": {"type": "integer", "description": "Number of days to look ahead (positive) or behind (negative). Default 0 = today."}
                }
            }
        }
    }
]


def make_clickable(text: str) -> str:
    """Wraps absolute paths in file:// links for clickable terminal output."""
    # Simple heuristic: find absolute paths or paths starting with ./ or ~
    # Regex to find potential paths: /[^ \n"']+\.[a-zA-Z0-9]+ or similar
    # But files might not have extensions.
    # Let's focus on what we expect: /home/... or relative paths in ZK.
    
    def repl(match):
        path = match.group(0)
        # Verify it exists to avoid over-linking? No, expensive.
        # Just resolve ~
        expanded = os.path.expanduser(path)
        if os.path.isabs(expanded):
             return f"[{path}](file://{expanded})"
        return path

    import re
    # Match strings starting with / or ~/ that look like paths
    # This is a bit risky for false positives, but let's try.
    # path chars: alphanumeric, _, -, /, .
    return re.sub(r'(?:/|~/)[a-zA-Z0-9_\-\./]+', repl, text)

# --- Main Logic ---

def execute_tool(fn_name: str, args: dict) -> str:
    """Execute a tool by name with arguments."""
    try:
        if fn_name == "search_notes":
            return search_notes(**args)
        elif fn_name == "read_note":
            return read_note(**args)
        elif fn_name == "open_note":
            return open_note(**args)
        elif fn_name == "search_bibliography":
            return search_bibliography(**args)
        elif fn_name == "run_restricted_command":
            return run_restricted_command(**args)
        elif fn_name == "update_memory":
            return update_memory(**args)
        elif fn_name == "create_author_note":
            return create_author_note(**args)
        elif fn_name == "create_lecture_note":
            return create_lecture_note(**args)
        elif fn_name == "create_literature_note":
            return create_literature_note(**args)
        elif fn_name == "add_note_content":
            return add_note_content(**args)
        elif fn_name == "get_schedule":
            return get_schedule(**args)
        else:
            return f"Error: Unknown tool {fn_name}"
    except Exception as e:
        return f"Error executing {fn_name}: {e}"

@app.command()
def chat(
    message: Optional[str] = typer.Argument(None, help="Initial message to the AI"),
):
    """Start a chat session with your Zettelkasten AI."""
    client = get_client()
    
    zk_help = get_zk_help()
    memory = load_memory()
    state = load_state()
    
    current_model = state.get("model", MODEL)

    base_system_prompt = f"""You are a helpful assistant managing a Zettelkasten note archive at {ZK_ROOT}. 

You have access to the full `zk` CLI. Here is the help documentation:
{zk_help}

You also have a memory file to store useful patterns/recipes.
CURRENT MEMORY (loaded at start):
{memory if memory else '(Empty)'}

GUIDELINES:
1. Use `search_notes` for quick searches.
2. Use `run_restricted_command` to execute specific `zk` commands (e.g., `zk new`, `zk tag`, complex `zk list`).
3. Use `update_memory` to save successful command patterns or user preferences for future use.
4. When asking    2. **Folder Structure**:
        - `sources/`: Literature, lectures, seminars, and other source materials.
        - `main/`: Core Zettelkasten notes, ideas, and concepts.
        - `projects/`: Specific projects like thesis, class notes, term papers.
        - `admin/`: Schedules, todo lists, administrative tasks.
        - `logs/`: Worklogs and daily logs.
        - `attachments/`: Images, PDFs, and other non-text files.
        - `inbox/`: New items waiting to be processed and filed.

    3. **Note Creation**:
        - Use the specific tools provided for creating different types of notes.
        - **Literature Notes** (`sources/`): Use `create_literature_note` for books, papers, articles.
        - **Author Notes** (`sources/authors/`): Use `create_author_note`.
        - **Lecture Notes** (`sources/`): Use `create_lecture_note`.
        - **Project/Main/Other**: Use `run_restricted_command` with `zk new` and appropriate flags/templates.
 for everything else (projects, claims, etc.).
        - **Preferred:** Pass `content` to `run_restricted_command` to create and fill note in one step.
          Example: `run_restricted_command(cmd="zk new ...", content="# My Content...")`
        - Alternative: Use `zk new` to create, then `add_note_content(path, content)` to fill.
        - Do NOT use `zk edit` inside `run_restricted_command` as it is interactive and will hang.

5. Use `get_schedule` to check for lectures.
    - Use positive `days_range` for upcoming, negative for past (e.g., -7 for last week).
    - Matches in schedule often have more data in BibTeX: use `search_bibliography` to find author/title/key details.
    - **Extract the course/event name from the schedule.**
    - **Search for it first** using `search_notes` to see if a main note exists (e.g., "Philosophy of God").
    - If a clear match is found, pass it as `upstream` (e.g., "[[Philosophy of God]]").
    - If no clear match is found, **leave `upstream` empty** (do not invent links).
    - If confident in the data, run `create_lecture_note` immediately.
    - If unsure (ambiguous match, missing data), **ask me for confirmation** before defining the note.
6. Be concise.
7. When mentioning files, try to use absolute paths or paths relative to root so I can click them.
"""

    messages = [
        {"role": "system", "content": base_system_prompt}
    ]
    
    if message:
        messages.append({"role": "user", "content": message})
        console.print(f"[bold blue]User:[/bold blue] {message}")
    else:
        console.print("[bold green]Welcome to Zettlekasten LLM assistant![/bold green]")
        console.print(f"[dim]Loaded memory ({len(memory)} chars).[/dim]")
        console.print(f"[dim]Initial Model: {current_model}[/dim]")
        console.print("[dim]Type '/flash' or '/pro' to switch models.[/dim]")

    while True:
        try:
            if not message and len(messages) == 1: # Only system prompt
                 prompt_style = "[bold cyan]Pro[/bold cyan]" if "pro" in current_model else "[bold yellow]Flash[/bold yellow]"
                 user_input = console.input(f"\n{prompt_style} [bold blue]You:[/bold blue] ")
                 
                 # Check for slash commands
                 if user_input.strip() == "/flash":
                     current_model = "google/gemini-2.0-flash-001"
                     save_state({"model": current_model})
                     console.print(f"[yellow]Switched to {current_model} (saved)[/yellow]")
                     continue
                 elif user_input.strip() == "/pro":
                     # current_model = "google/gemini-3-pro-preview"
                     # save_state({"model": current_model})
                     console.print("[red]Pro model is currently disabled for cost saving.[/red]")
                     console.print(f"[yellow]Staying on {current_model}[/yellow]")
                     continue
                 
                 messages.append({"role": "user", "content": user_input})

            response = client.chat.completions.create(
                model=current_model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto"
            )
            
            msg = response.choices[0].message
            messages.append(msg)

            if msg.tool_calls:
                console.print(f"[italic dim]Tool calls: {len(msg.tool_calls)}[/italic dim]")
                for tool_call in msg.tool_calls:
                    fn_name = tool_call.function.name
                    args = json.loads(tool_call.function.arguments)
                    
                    console.print(f"[dim]Running {fn_name}({args})...[/dim]")
                    
                    result = ""
                    result = execute_tool(fn_name, args)
                    
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": str(result)
                    })
                
                # Get follow-up response
                # Loop continues to process tool results
                message = "continue" # flag to continue loop without input
            else:
                content = msg.content
                if content:
                    # Post-process for links
                    clickable_content = make_clickable(content)
                    console.print(Markdown(clickable_content))
                
                # Ready for next input
                prompt_style = "[bold cyan]Pro[/bold cyan]" if "pro" in current_model else "[bold yellow]Flash[/bold yellow]"
                user_input = console.input(f"\n{prompt_style} [bold blue]You:[/bold blue] ")
                
                # Check for slash commands in continuous loop too
                if user_input.strip() == "/flash":
                     current_model = "google/gemini-3-flash-preview"
                     save_state({"model": current_model})
                     console.print(f"[yellow]Switched to {current_model} (saved)[/yellow]")
                     message = None
                     continue
                elif user_input.strip() == "/pro":
                     current_model = "google/gemini-3-pro-preview"
                     save_state({"model": current_model})
                     console.print(f"[cyan]Switched to {current_model} (saved)[/cyan]")
                     message = None
                     continue

                messages.append({"role": "user", "content": user_input})
                message = None # Reset initial message flag

        except KeyboardInterrupt:
            console.print("\n[yellow]Goodbye![/yellow]")
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            break

if __name__ == "__main__":
    app()

