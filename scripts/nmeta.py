#!/usr/bin/env python3
import os
import sys
import json
import re
import glob
import subprocess
import tempfile
import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from typing import List, Optional
from openai import OpenAI
from difflib import unified_diff

# Import paths from zk_utils
from zk_utils import ZK_ROOT, load_env

# --- Configuration ---
app = typer.Typer(help="Generate metadata (description, tags, mentioned authors) for Zettelkasten files via LLM.")
console = Console()

# Load environment variables
load_env(os.path.join(ZK_ROOT, ".env"))
load_env(os.path.join(os.path.dirname(__file__), ".env"))

MODEL = "google/gemini-3-flash-preview"

# --- Helper Functions ---

def get_client():
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        console.print("[red]Error: OPENROUTER_API_KEY not found in environment.[/red]")
        sys.exit(1)
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key
    )

def generate_metadata(file_content: str, filename: str):
    """Calls Gemini to generate metadata suggestions."""
    client = get_client()
    
    # Extract current metadata to inform the AI
    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n', file_content, re.DOTALL)
    current_meta = fm_match.group(1) if fm_match else ""

    system_prompt = """You are a metadata extraction expert for a Zettelkasten archive.
Extract or suggest the following fields from the provided note content:
1. 'description': A concise, one-sentence summary of the note.
2. 'authors': A list of authors/thinkers mentioned in the text. Format these as wikilinks, e.g., '[[First Last]]'.

Rule: Do NOT suggest tags. Only suggest 'description' and 'authors'.
Rule: Do NOT include the author of the note (if identified) in the 'authors' (mentioned thinkers) list.
Rule: If the information is already present and accurate in the current metadata, you can still suggest it, but prioritize new or better-formated information.

Return only a valid JSON object with these keys: 'description', 'authors'.
"""

    prompt = f"File: {filename}\n\nCurrent Metadata:\n{current_meta}\n\nFull Content:\n{file_content}"
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result_str = response.choices[0].message.content
        return json.loads(result_str)
    except Exception as e:
        console.print(f"[red]Error calling AI: {e}[/red]")
        return None

def merge_description(content: str, description: str):
    """Inserts or updates description in frontmatter."""
    if not description: return content
    
    # Extract frontmatter
    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if not fm_match: return content
    fm = fm_match.group(1)
    
    if re.search(r'^description:', fm, re.MULTILINE):
        # Overwrite existing description
        fm = re.sub(r'^description:.*$', f'description: "{description}"', fm, flags=re.MULTILINE)
    else:
        # Append to frontmatter
        fm = fm.rstrip() + f'\ndescription: "{description}"'
    
    return f"---\n{fm}\n---\n" + content[fm_match.end():]

def merge_tags(content: str, new_tags: List[str]):
    """Merges tags into the tags: line, handling both [ ] and - formats."""
    if not new_tags: return content
    
    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if not fm_match: return content
    fm = fm_match.group(1)
    
    # Add '#' to new tags if missing
    new_tags_prefixed = [t if t.startswith('#') else f'#{t}' for t in new_tags]
    
    tag_match = re.search(r'^tags:\s*(.*?)(\n[a-z_]+:|\n---|$)', fm, re.MULTILINE | re.DOTALL)
    if tag_match:
        tag_content = tag_match.group(1).strip()
        if tag_content.startswith('[') and tag_content.endswith(']'):
            # Bracketed format
            existing_tags = [t.strip().strip('"').strip("'") for t in tag_content[1:-1].split(',') if t.strip()]
        else:
            # Bulleted or single line format
            existing_tags = re.findall(r'^\s*-\s*(.*)', tag_content, re.MULTILINE)
            if not existing_tags:
                existing_tags = [t.strip() for t in tag_content.split(',') if t.strip()]
        
        # Deduplicate and normalize (ensure all have #)
        all_tags = existing_tags + new_tags_prefixed
        normalized = []
        seen = set()
        for t in all_tags:
            clean = t.lstrip('#')
            if clean not in seen:
                normalized.append(f'#{clean}')
                seen.add(clean)
        
        new_tag_line = 'tags: [ ' + ', '.join([f'"{t}"' for t in normalized]) + ' ]'
        fm = fm[:tag_match.start()] + new_tag_line + fm[tag_match.end()-len(tag_match.group(2)):]
    else:
        new_tag_line = 'tags: [ ' + ', '.join([f'"{t}"' for t in [t if t.startswith("#") else f"#{t}" for t in new_tags]]) + ' ]'
        fm = fm.rstrip() + f'\n{new_tag_line}'
        
    return f"---\n{fm}\n---\n" + content[fm_match.end():]

def merge_authors(content: str, new_authors: List[str]):
    """Merges authors into mentioned_thinkers: block."""
    if not new_authors: return content
    
    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if not fm_match: return content
    fm = fm_match.group(1)
    
    # Ensure authors are wikilinks
    new_authors = [a if a.startswith('[[') else f'[[{a}]]' for a in new_authors]
    
    author_match = re.search(r'^mentioned_thinkers:\s*(.*?)(\n[a-z_]+:|\n---|$)', fm, re.MULTILINE | re.DOTALL)
    if author_match:
        author_content = author_match.group(1).strip()
        existing_authors = [a.strip() for a in re.findall(r'^\s*-\s*(.*)', author_content, re.MULTILINE)]
        
        # Deduplicate and normalize (ensure all have [[ ]])
        all_authors = existing_authors + new_authors
        normalized = []
        seen = set()
        for a in all_authors:
            # Clean for comparison (lowercase, strip brackets and whitespace)
            clean = a.strip().strip('[').strip(']').lower()
            if clean not in seen:
                # Keep original format but ensure brackets
                orig_clean = a.strip().strip('[').strip(']')
                normalized.append(f'[[{orig_clean}]]')
                seen.add(clean)
        
        new_author_block = "mentioned_thinkers:\n" + "\n".join([f"  - {a}" for a in normalized])
        fm = fm[:author_match.start()] + new_author_block + fm[author_match.end()-len(author_match.group(2)):]
    else:
        new_author_block = "mentioned_thinkers:\n" + "\n".join([f"  - {a}" for a in [a if a.startswith("[[") else f"[[{a.strip().strip('[').strip(']') }]]" for a in new_authors]])
        fm = fm.rstrip() + f'\n{new_author_block}'
        
    return f"---\n{fm}\n---\n" + content[fm_match.end():]

def show_diff(original: str, suggested: str, filename: str):
    """Shows a colorized diff using Rich."""
    diff = list(unified_diff(
        original.splitlines(keepends=True),
        suggested.splitlines(keepends=True),
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}"
    ))
    
    if not diff:
        return False

    diff_text = "".join(diff)
    syntax = Syntax(diff_text, "diff", theme="monokai", line_numbers=False)
    console.print(Panel(syntax, title=f"Changes for [bold]{filename}[/bold]"))
    return True

def handle_file(filepath: str):
    """Processes a single file: AI suggestion -> Combined Diff -> Unified Review."""
    if not os.path.exists(filepath):
        console.print(f"[red]File not found: {filepath}[/red]")
        return

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    console.print(f"[cyan]Processing [bold]{filepath}[/bold]...[/cyan]")
    suggestions = generate_metadata(content, os.path.basename(filepath))
    
    if not suggestions:
        return

    new_content = content
    desc_suggestion = suggestions.get('description', '')
    if desc_suggestion:
        desc_suggestion = desc_suggestion.strip().rstrip('.') + " (gen. by gemini)."
    new_content = merge_description(new_content, desc_suggestion)
    new_content = merge_authors(new_content, suggestions.get('authors', []))
    
    if not show_diff(content, new_content, os.path.basename(filepath)):
        console.print("[green]No changes suggested by AI.[/green]")
        return

    while True:
        action = input("\nAccept [y], Edit [e], Skip [s], Quit [q]? ").lower()
        
        if action == 'y':
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            console.print(f"[green]Saved {filepath}[/green]")
            break
        elif action == 'e':
            with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as tmp:
                tmp.write(new_content)
                tmp_path = tmp.name
            
            editor = os.getenv("EDITOR", "hx")
            subprocess.run([editor, tmp_path])
            
            with open(tmp_path, "r", encoding="utf-8") as f:
                new_content = f.read()
            
            os.unlink(tmp_path)
            
            if not show_diff(content, new_content, os.path.basename(filepath)):
                break
            continue
        elif action == 's':
            console.print("[yellow]Skipped.[/yellow]")
            break
        elif action == 'q':
            console.print("[red]Quitting.[/red]")
            sys.exit(0)
        else:
            console.print("[red]Invalid action.[/red]")

# --- Main CLI ---

@app.command()
def main(
    paths: List[str] = typer.Argument(..., help="Files or glob patterns to process.")
):
    """Process files to generate and review metadata suggestions."""
    all_files = []
    for p in paths:
        if '*' in p or '?' in p:
            all_files.extend(glob.glob(p, recursive=True))
        else:
            all_files.append(p)
    
    md_files = [f for f in all_files if f.endswith('.md') and os.path.isfile(f)]
    
    if not md_files:
        console.print("[yellow]No markdown files found to process.[/yellow]")
        return

    console.print(f"[bold green]Found {len(md_files)} files to process.[/bold green]")
    
    for f in md_files:
        handle_file(f)

if __name__ == "__main__":
    app()
