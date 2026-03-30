#!/usr/bin/env python3
import os
import sys
import json
import glob
import base64
import subprocess
import urllib.request
import urllib.error
import re
import argparse
import argparse
import shutil
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.markdown import Markdown
from rich.table import Table
from rich import box
from rich.table import Table
from rich import box
from zk_utils import ZK_ROOT, ZK_BINARY, slugify, load_env, escape_zk_arg, format_tags_for_frontmatter

# Initialize Rich Console
console = Console()

# Load .env from ZK_ROOT or current directory
load_env(os.path.join(ZK_ROOT, ".env"))

# Configuration
INBOX_DIR = os.path.join(ZK_ROOT, "inbox/handnotes")
PROCESSED_DIR = os.path.join(ZK_ROOT, "inbox/processednotes")
# Using Gemini 3 Pro via OpenRouter
MODEL = "google/gemini-3-pro-preview"
MODEL_NAME = os.environ.get("OPENROUTER_MODEL", "google/gemini-3-pro-preview")

API_KEY = os.environ.get("OPENROUTER_API_KEY")


# --- Pydantic Models for Validation ---

class NoteModel(BaseModel):
    content: str
    images: List[str]

class NoteListResult(BaseModel):
    notes: List[NoteModel]

class SequenceCheckResult(BaseModel):
    issues: List[str]
    is_logical: bool

class MetadataResult(BaseModel):
    description: str
    tags: List[str]
    type: str = Field(description="Must be one of: 'lecture', 'literature', 'general'")
    wikilinks: List[str]
    date: Optional[str] = None
    title: str
    sanitized_title: str
    upstream: Optional[str] = None
    author: Optional[str] = "Unknown"

# --- Helper Functions ---

def repair_json(json_str):
    """
    Attempts to repair common JSON errors from LLMs, specifically unescaped backslashes.
    """
    if not json_str:
        return ""
        
    # Remove markdown code blocks if present
    json_str = json_str.replace('```json', '').replace('```', '').strip()
    
    # regex to find backslashes that are NOT valid escape sequences
    # Valid escapes: \" \\ \/ \b \f \n \r \t \uXXXX
    # We want to find a backslash that is NOT followed by one of these.
    # But python regex behavior with backslashes is tricky.
    # Pattern: backslash not followed by ["\/bfnrtu]
    # We need to escape the backslash in the regex string itself -> \\\\
    
    # Replacement: double backslash -> \\\\ (literal backslash in JSON string)
    
    try:
        # Simple first pass: replace \[ with \\[ which is valid json for literal [
        # The user error was specific to \[sic] -> \ is escape, [ is not valid escape char.
        # So it fails for \[, \], etc.
        
        # Replace backslash followed by anything that ISN'T a valid escape char
        # with double backslash + that char.
        
        # constructing regex:
        # (?<!\\)\\(?!["\\/bfnrtu])
        # Lookbehind for no backslash (to avoid matching the second \ of \\)
        # Match a backslash
        # Lookahead for NOT a valid escape char
        
        pattern = r'(?<!\\)\\(?!["\\/bfnrtu])'
        
        # verification:
        # input: "\[sic]"
        # match: \ (not preceded by \, not followed by valid)
        # replace with \\
        
        fixed_str = re.sub(pattern, r'\\\\', json_str)
        return fixed_str
    except Exception as e:
        print(f"Warning: JSON repair failed: {e}")
        return json_str

def get_folder_size_str(path):
    if not os.path.exists(path):
        return "0.00 MB"
    total_size = 0
    for dirpath, _, filenames in os.walk(path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if not os.path.islink(fp):
                total_size += os.path.getsize(fp)
    size_mb = total_size / (1024 * 1024)
    return f"{size_mb:.2f} MB"

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def call_llm(prompt, images=None, response_format=None):
    url = "https://openrouter.ai/api/v1/chat/completions"
    
    messages = []
    
    # User message
    user_content = [{"type": "text", "text": prompt}]
    
    if images:
        for img_path in images:
            base64_image = encode_image(img_path)
            user_content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}"
                }
            })
            
    messages.append({"role": "user", "content": user_content})
    
    data = {
        "model": MODEL_NAME,
        "messages": messages
    }
    
    if response_format:
        data["response_format"] = response_format

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode('utf-8'),
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/severingartland/zk-scripts", # Optional
            }
        )
        
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0]['message']['content']
                return content
            else:
                print(f"Error: Unexpected API response: {result}")
                return None
                
    except urllib.error.HTTPError as e:
        console.print(f"[bold red]HTTP Error:[/bold red] {e.code} {e.reason}")
        console.print(e.read().decode('utf-8'))
        return None
    except Exception as e:
        console.print(f"[bold red]Error calling API:[/bold red] {e}")
        return None

def create_pdf(image_paths, output_path):
    # Determine command: prefer 'magick' (IMv7), fallback to 'convert' (IMv6)
    # Added compression options: -compress jpeg -quality 60
    # ensure re-sampling if resolution is crazy high? 
    # For now just quality/compression.
    COMMON_ARGS = ["-compress", "jpeg", "-quality", "60"]
    try:
        cmd = ["magick"] + image_paths + COMMON_ARGS + [output_path]
        subprocess.run(cmd, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        try:
             # Fallback to convert
            cmd = ["convert"] + image_paths + COMMON_ARGS + [output_path]
            subprocess.run(cmd, check=True)
            subprocess.run(cmd, check=True)
        except Exception as e:
            console.print(f"[bold red]Error creating PDF:[/bold red] {e}")
            return False
    return True

def convert_pdfs_to_images(inbox_dir, trash_dir):
    """
    Convert all PDFs in inbox to images using pdftoppm (preferred) or magick.
    Moves processed PDFs to trash.
    """
    pdf_files = glob.glob(os.path.join(inbox_dir, "*.pdf"))
    if not pdf_files:
        return

    console.print(f"[bold blue]Found {len(pdf_files)} PDFs. Converting to images...[/bold blue]")

    for pdf_path in pdf_files:
        filename = os.path.basename(pdf_path)
        name_stem = os.path.splitext(filename)[0]
        
        # Output prefix: inbox/filename_stem
        # pdftoppm will add -1.jpg, -2.jpg etc.
        output_prefix = os.path.join(inbox_dir, name_stem)
        
        try:
            # Try pdftoppm first (usually faster/better for simple extraction)
            # -jpeg: output jpeg
            # -r 200: 200 dpi (good balance)
            cmd = ["pdftoppm", "-jpeg", "-r", "200", pdf_path, output_prefix]
            subprocess.run(cmd, check=True)
            console.log(f"Converted: {filename}")
            
            # Move PDF to trash
            dest_path = os.path.join(trash_dir, filename)
            if os.path.exists(dest_path):
                 dest_path = os.path.join(trash_dir, f"{name_stem}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf")
            
            shutil.move(pdf_path, dest_path)
            console.log(f"Moved PDF to trash: {filename}")
            
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            console.print(f"[bold yellow]pdftoppm failed for {filename}, trying magick...[/bold yellow]")
            try:
                # Fallback to magick
                # magick -density 200 file.pdf -quality 90 file-%03d.jpg
                output_pattern = os.path.join(inbox_dir, f"{name_stem}-%03d.jpg")
                cmd = ["magick", "-density", "200", pdf_path, "-quality", "90", output_pattern]
                subprocess.run(cmd, check=True)
                console.log(f"Converted with magick: {filename}")
                
                # Move PDF
                dest_path = os.path.join(trash_dir, filename)
                if os.path.exists(dest_path):
                     dest_path = os.path.join(trash_dir, f"{name_stem}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf")
                shutil.move(pdf_path, dest_path)
                
            except Exception as e2:
                 console.print(f"[bold red]Failed to convert PDF {filename}:[/bold red] {e2}")



def get_zk_tags():
    """Fetch valid tags from zk."""
    try:
        # Try JSON format first
        result = subprocess.run(
            [ZK_BINARY, "tag", "list", "--format", "json"],
            capture_output=True, text=True, cwd=ZK_ROOT
        )
        if result.returncode == 0:
            try:
                tags = json.loads(result.stdout)
                # If list of strings
                if isinstance(tags, list) and len(tags) > 0 and isinstance(tags[0], str):
                    return tags
                # If list of objects (some zk versions)
                if isinstance(tags, list) and len(tags) > 0 and isinstance(tags[0], dict):
                     return [t.get('name') for t in tags if t.get('name')]
            except json.JSONDecodeError:
                pass
        
        # Fallback to plain list
        result = subprocess.run(
            [ZK_BINARY, "tag", "list", "--quiet"],
            capture_output=True, text=True, cwd=ZK_ROOT
        )
        if result.returncode == 0:
            return [line.strip() for line in result.stdout.splitlines() if line.strip()]
            
    except Exception as e:
        console.print(f"[bold yellow]Warning:[/bold yellow] Could not fetch tags: {e}")
    return []

def safe_yaml_dump(data):
    """
    Dump a dictionary to a YAML string manually to ensure safety and correct formatting.
    Handles strings, lists, and basic types.
    """
    lines = ["---"]
    for key, value in data.items():
        if value is None:
            continue
            
        if isinstance(value, list):
            # For tags and wikilinks, we might want flow style or block style
            # User example: tags: ["#tag1", "#tag2"]
            # But standard ZK might prefer - tag1
            # Let's stick to the user's previous format request or standard YAML
            # The prompt requested: tags: ["tag1", "tag2"]
            # We will format lists as: key: ["val1", "val2"] for inline lists (like tags) if short
            # OR block list.
            # safe approach:
            
            if not value:
                lines.append(f"{key}: []")
            else:
                formatted_list = []
                for item in value:
                     sanitized = str(item).replace('"', '\\"')
                     formatted_list.append(f'"{sanitized}"')
                lines.append(f"{key}: [{', '.join(formatted_list)}]")
                
        elif isinstance(value, str):
            # Escape quotes
            sanitized = value.replace('"', '\\"')
            lines.append(f'{key}: "{sanitized}"')
        else:
            lines.append(f"{key}: {value}")
            
    lines.append("---")
    return "\n".join(lines)

def escape_brackets(text):
    """
    Escape [ and ] that are NOT part of a markdown link or wikilink.
    Rough approximation:
    - Don't touch [[...]] (Wikilinks)
    - Don't touch [...](...) (Markdown links)
    - Escape other [...]
    
    Easier approach: 
    Regex to find `[` that is NOT followed by `[` or `...](`? 
    This is complex to do perfectly with regex alone. 
    
    Safe strategy: User asked to "make sure [] that arent links are escaped properly".
    We will rely on the LLM to do this mostly, but we can do a pass.
    
    Let's try to escape standalone [...].
    """
    # Placeholder for now, relying on prompt instructions primarily, 
    # but we can try to escape unescaped [ if it's not [[ or part of a link.
    # For now, we will trust the LLM prompt instruction which we'll add.
    return text

def get_schedules_context():
    """Load content from markdown files in SCHEDULES directory or paths."""
    schedules_env = os.environ.get("SCHEDULES")
    if not schedules_env:
        return ""
    
    # Support multiple paths separated by colon (like PATH)
    paths = [p.strip() for p in schedules_env.split(':') if p.strip()]
    
    files_to_read = []
    for p in paths:
        p = os.path.expanduser(p)
        if not os.path.exists(p):
            continue
            
        if os.path.isdir(p):
            # Find all markdown files
            for ext in ['*.md', '*.markdown', '*.txt']:
                files_to_read.extend(glob.glob(os.path.join(p, ext)))
                # Case insensitive check if needed, but standard extensions usually lowercase
        else:
            files_to_read.append(p)
            
    # Remove duplicates and sort
    files_to_read = sorted(list(set(files_to_read)))
    
    context_parts = []
    for fpath in files_to_read:
        try:
            with open(fpath, 'r') as f:
                content = f.read()
                filename = os.path.basename(fpath)
                context_parts.append(f"--- Schedule: {filename} ---\n{content}\n")
        except Exception as e:
            print(f"Warning: Could not read schedule file {fpath}: {e}")
         
    return "\n".join(context_parts)

def main():
    parser = argparse.ArgumentParser(description="Process handwritten notes.")
    parser.add_argument("--dry-run", action="store_true", help="Run without actual API calls (mock response)")
    args = parser.parse_args()

    if not args.dry_run and not API_KEY:
        print("Error: OPENROUTER_API_KEY environment variable not set.")
        sys.exit(1)

    if not os.path.exists(INBOX_DIR):
        print(f"Inbox directory not found: {INBOX_DIR}")
        return
        
    if not os.path.exists(PROCESSED_DIR):
        os.makedirs(PROCESSED_DIR)
        
    TRASH_DIR = os.path.join(INBOX_DIR, ".trash")
    if not os.path.exists(TRASH_DIR):
        os.makedirs(TRASH_DIR)
        
    # Print trash size
    trash_size = get_folder_size_str(TRASH_DIR)
    
    console.print(Panel(
        f"[bold]Current Size:[/bold] {trash_size}\n[bold]Location:[/bold] {TRASH_DIR}\n[italic]Remember to empty it periodically![/italic]",
        title="🗑️  Trash Folder Info",
        border_style="yellow",
        expand=False
    ))
        
    # Get valid tags
    valid_tags = get_zk_tags()
    console.log(f"Loaded {len(valid_tags)} tags from zk.")
    
    # Get Schedules Context
    schedules_context = get_schedules_context()
    if schedules_context:
        console.log(f"Loaded schedules context ({len(schedules_context)} chars).")

    # 0. Convert PDFs to images
    if not args.dry_run:
        convert_pdfs_to_images(INBOX_DIR, TRASH_DIR)
    else:
        pdfs = glob.glob(os.path.join(INBOX_DIR, "*.pdf"))
        if pdfs:
            console.print(f"[yellow][DRY RUN] Would convert {len(pdfs)} PDFs to images and move to trash.[/yellow]")

    # 1. Find images
    image_extensions = ['*.jpg', '*.jpeg', '*.png', '*.webp']
    images = []
    for ext in image_extensions:
        images.extend(glob.glob(os.path.join(INBOX_DIR, ext)))
        # case insensitive? glob is usually case sensitive on linux
        images.extend(glob.glob(os.path.join(INBOX_DIR, ext.upper())))
    
    if not images:
        console.print("[bold red]No images found in inbox.[/bold red]")
        return
        
    images.sort()
    console.print(f"[bold green]Found {len(images)} images.[/bold green] Processing...")

    # 2. Pass 1: Transcription and Segmentation
    prompt_pass1 = """
    Analyze these handwritten notes. 
    1. Transcribe the text into Markdown, preserving structure (headers, lists, etc).
    2. IMPORTANT: Structure the text as PARAGRAPHS by default. Only use lists if explicitly present.
    3. ESCAPING: Output VALID JSON. If the text contains backslashes or brackets, you MUST escape them. 
       - Example: For "[sic]", write "\\[sic\\]" in the JSON string.
       - Example: For a literal backslash, write "\\\\".
    4. Identify distinct notes. If the images contain multiple separate topics/notes, split them.
    5. Return a JSON object with this structure:
    {
        "notes": [
            {
                "content": "Markdown content...",
                "images": ["filename1.jpg", "filename2.jpg"] 
            }
        ]
    }
    IMPORTANT: 
    -Map EACH input image to the note it belongs to.
    -If an image spans multiple notes, list it in both or split logically.
    -The "images" list must use the EXACT filenames provided.
    -Do not include markdown code block syntax (```json) in the response.
    """
    
    # We need to tell the LLM the filenames so it can map them back
    # We will prepend the filename to the image user_content? No, the API doesn't support 'caption' easily in current message format for all providers.
    # BETTER STRATEGY: 
    # The API generally treats images as a sequence. 
    # I will rely on the index or just pass all images and hope Gemini correlates them.
    # OR: detailed prompt saying "Image 1 is filename X, Image 2 is filename Y..." in text.
    
    image_list_text = "\n".join([f"Image {i+1}: {os.path.basename(img)}" for i, img in enumerate(images)])
    prompt_pass1 += f"\n\nInput Images:\n{image_list_text}"
    
    image_list_text = "\n".join([f"Image {i+1}: {os.path.basename(img)}" for i, img in enumerate(images)])
    prompt_pass1 += f"\n\nInput Images:\n{image_list_text}"
    
    
    # Track command errors
    command_errors = []
    
    data_pass1 = None

    with console.status("[bold green]Pass 1: Transcription and Segmentation...[/bold green]", spinner="dots"):
        if args.dry_run:
            console.log("[DRY RUN] Mocking API Response 1")
            # Creating a mock response that matches found images to test PDF generation
            mock_images = [os.path.basename(img) for img in images]
            data_pass1 = {
                "notes": [
                    {
                        "content": "# Test Note\nThis is a dummy transcription with \\[brackets\\] that should be escaped.",
                        "images": mock_images
                    }
                ]
            }
        else:
            response_1 = call_llm(prompt_pass1, images, response_format={"type": "json_object"})
            
            if not response_1:
                console.print("[bold red]Failed to get response from Pass 1.[/bold red]")
                return

            try:
                # Clean up potentially bad JSON
                cleaned_response_1 = repair_json(response_1)
                data_json = json.loads(cleaned_response_1)
                
                # Validate with Pydantic
                validated_pass1 = NoteListResult.model_validate(data_json)
                # Convert back to dict for generic usage if needed, or use object
                # We'll use the dict form for now to keep downstream code compatible
                data_pass1 = validated_pass1.model_dump()
                
            except json.JSONDecodeError as e:
                console.print("[bold red]Error decoding JSON from Pass 1.[/bold red]")
                console.print(f"Details: {e}")
                console.print("Response was (snippet):", response_1[:500] + "...")
                return
            except Exception as e: # Pydantic validation error
                console.print(f"[bold red]Validation Error in Pass 1:[/bold red] {e}")
                console.print("Response was:", response_1)
                return
                
    if not data_pass1:
        return

    notes_list = data_pass1.get('notes', [])
    total_notes = len(notes_list)
    console.print(f"[bold green]Pass 1 Complete. Found {total_notes} notes.[/bold green]")

    # Pass 1.5: Image Sequence Check
    all_warnings = []
    
    with console.status("[bold green]Pass 1.5: Checking image sequence...[/bold green]", spinner="dots"): 
        pass1_5_data = None
        
        prompt_pass1_5 = """
        Review the assignment of images to notes. 
        Check if the image filenames within each note AND across the sequence of notes follow a logical order.
        
        Common logic: 
        - Filenames often have timestamps (e.g. 20231027_123045) or counters (scan_01, scan_02).
        - Images in a single note should usually be sequential (e.g. scan_01, scan_02).
        - The next note should start with an image that is sequentially AFTER the previous note's images.
        
        Identify any:
        - Gaps in sequence (missing pages?)
        - Out-of-order images (e.g. scan_03 before scan_02)
        - Strange groupings (e.g. note 1 has scan_01 and scan_05, note 2 has scan_02..04)
        
        Return JSON:
        {
            "issues": ["Warning: Note 1 has images out of order...", "Warning: Gap between Note 1 and Note 2..."],
            "is_logical": true/false
        }
        If everything looks fine, return "issues": [] and "is_logical": true.
        """
        
        pass1_5_input = json.dumps(data_pass1, indent=2)
        prompt_pass1_5 += f"\n\nInput Data:\n{pass1_5_input}"
        
        if args.dry_run:
            console.log("[DRY RUN] Mocking Sequence Check")
            pass1_5_data = {"issues": [], "is_logical": True} 
        else:
            response_1_5 = call_llm(prompt_pass1_5, response_format={"type": "json_object"})
            if response_1_5:
                try:
                    cleaned_1_5 = repair_json(response_1_5)
                    pass1_5_data = json.loads(cleaned_1_5)
                except Exception as e:
                    console.print(f"[bold yellow]Warning:[/bold yellow] Could not parse sequence check response: {e}")
            else:
                 console.print("[bold yellow]Warning:[/bold yellow] Failed to get response for sequence check.")

        # Process results (Common for both)
        if pass1_5_data:
            try:
                validated_1_5 = SequenceCheckResult.model_validate(pass1_5_data)
                
                if validated_1_5.issues:
                    console.print(Panel(
                        "\n".join([f"[red]- {issue}[/red]" for issue in validated_1_5.issues]),
                        title="⚠️  SEQUENCE WARNINGS",
                        border_style="red"
                    ))
                    all_warnings.extend(validated_1_5.issues)
                else:
                    console.log("[green]Image sequence looks logical.[/green]")
                    
            except Exception as e:
                console.print(f"[bold yellow]Warning:[/bold yellow] Could not validate sequence result: {e}")

    # 3. Process each note
    
    for i, note in enumerate(notes_list):
        console.rule(f"[bold blue]Processing Note {i+1}/{total_notes}[/bold blue]")
        
        content = note.get('content', '')
        note_images = note.get('images', [])
        
        # Resolve full paths for note images
        # The LLM returns filenames. We confirm matches.
        full_note_img_paths = []
        for img_name in note_images:
            # Find in our original list
            found = False
            for orig_path in images:
                if os.path.basename(orig_path) == img_name:
                    full_note_img_paths.append(orig_path)
                    found = True
                    break
            if not found:
                console.print(f"[bold yellow]Warning:[/bold yellow] LLM referenced unknown image {img_name}")
                
        # Pass 2: Metadata
        tags_list_str = ", ".join(valid_tags[:500]) # Limit context window if too many tags
        
        
        prompt_pass2 = f"""
        Analyze this markdown note content and generate metadata.
        
        Content:
        {content}
        
        Valid Tags: {tags_list_str}
        
        Schedules/Context:
        {schedules_context}
        
        Tasks:
        1. Generate a 1-sentence description.
        2. Generate tags (comma separated). IMPORTANT: BE CONSERVATIVE. Only include strictly relevant tags. Prefer Valid Tags.
        3. Determine type. STRICTLY choose one:
           - "lecture" (for classes, seminars, conferences, talks)
           - "literature" (for book summaries, reading notes, papers)
           - "general" (for random thoughts, ideas, standard permanent notes)
        4. List wikilinks to thinkers/authors mentioned (e.g. [[Kant]]).
        5. Extract the DATE written in the note (e.g. "Oct 27, 2023"). Format: YYYY-MM-DD. If none, return null.
        6. Generate a sanitized title for the filename.
        7. Identify 'upstream' class/event. Return null if none.
        8. Extract the Speaker/Author. Default to "Unknown".
        
        Return JSON:
        {{
            "description": "...",
            "tags": ["#tag1", "tag2"], "old_tags": ["tag1", "tag2"],
            "type": "general" | "literature" | "general", 
            "wikilinks": ["[[Thinker]]"],
            "date": "YYYY-MM-DD",
            "title": "Title of Note",
            "sanitized_title": "title-of-note",
            "upstream": "[[Course]]",
            "author": "Speaker Name"
        }}
        """
        
        metadata = None
        with console.status("[bold green]Pass 2: Refining Metadata...[/bold green]", spinner="dots"):
            if args.dry_run:
                 console.log("[DRY RUN] Mocking API Response 2")
                 metadata = {
                     "description": note.get("content", "A test note description.")[:50] + "...", # Use content snippet or fix logic
                     "tags": note.get("tags", ["#tag1", "tag2"]),
                     "type": note.get("type", "general"),
                     "wikilinks": note.get("wikilinks", ["[[Test Thinker]]"]),
                     "date": "2023-11-15",
                     "title": note.get("title", "Test Note Title"),
                     "sanitized_title": slugify(note.get("title", "test-note-title")),
                     "upstream": "[[Test Course]]",
                     "author": note.get("author", "Unknown Speaker")
                 }
            else:
                response_2 = call_llm(prompt_pass2, response_format={"type": "json_object"})
                
                if not response_2:
                    console.print("[bold red]Failed Pass 2. Skipping.[/bold red]")
                    continue
                    
                try:
                    cleaned_response_2 = repair_json(response_2)
                    metadata_raw = json.loads(cleaned_response_2)
                    
                    # Validate
                    validated_meta = MetadataResult.model_validate(metadata_raw)
                    metadata = validated_meta.model_dump()
                    
                except json.JSONDecodeError as e:
                    console.print(f"[bold red]Error decoding JSON from Pass 2:[/bold red] {e}")
                    console.print("Response was:", response_2)
                    continue
                except Exception as e:
                    console.print(f"[bold red]Validation Error Pass 2:[/bold red] {e}")
                    continue
            
        # 4. Generate PDF
        sanitized_title = slugify(metadata.get('sanitized_title', f'note-{i}'))
        pdf_filename = f"{sanitized_title}.pdf"
        pdf_path = os.path.join(PROCESSED_DIR, pdf_filename)
        
        if full_note_img_paths:
            console.log(f"Generating PDF: [bold]{pdf_filename}[/bold]")
            if create_pdf(full_note_img_paths, pdf_path):
                console.log("[green]PDF created.[/green]")
            else:
                console.print("[bold red]PDF creation failed.[/bold red]")
        else:
            console.print("[yellow]No images mapped to this note, skipping PDF.[/yellow]")

        # 5. Create ZK Note
        # Prepare data for YAML dump
        
        # Prepare arguments
        # We need two sets of arguments:
        # 1. Raw strings for nlecture.py (which handles its own splitting/escaping)
        # 2. Escaped strings for direct zk calls (which need escaped commas for lists)
        
        # Tags
        tags_list = metadata.get('tags', [])
        # CLEAN tags: remove any existing '#' prefix to prevent double hashing by format_tags_for_frontmatter
        tags_list = [t.lstrip('#') for t in tags_list]
        
        tags_nlecture = ", ".join(tags_list) # Raw: "tag1, tag2"
        tags_formatted = format_tags_for_frontmatter(tags_list) # Formatted: '"#tag1", "#tag2"'
        tags_zk = escape_zk_arg(tags_formatted) # Escaped: '"#tag1"\, "#tag2"'
        
        # Thinkers
        thinkers_list = metadata.get('wikilinks', [])
        thinkers_nlecture = ", ".join(thinkers_list) # Raw output
        thinkers_zk = escape_zk_arg(", ".join(thinkers_list)) # Escaped for zk
        
        # Other metadata
        date_arg = metadata.get('date') or datetime.now().strftime('%Y-%m-%d')
        title_arg = metadata.get('title')
        note_type = metadata.get('type', 'general').lower()
        
        # Raw values (for nlecture)
        upstream_raw = metadata.get("upstream") or ""
        author_raw = metadata.get("author", "Unknown")
        description_raw = metadata.get("description", "")
        if description_raw:
            description_raw = description_raw.strip().rstrip('.') + " (gen. by gemini)."
        raw_files_raw = f"[[{pdf_filename}]]"
        
        # Escaped values (for zk new --extra)
        upstream_zk = escape_zk_arg(upstream_raw)
        author_zk = escape_zk_arg(author_raw)
        description_zk = escape_zk_arg(description_raw)
        raw_files_zk = f"[[{pdf_filename}]]" # Usually safe, but can escape if needed. brackets are fine.
        
        # Branching logic based on Type
        console.log(f"Detected Type: [bold cyan]{note_type}[/bold cyan]")
        
        cmd = []
        cwd = ZK_ROOT

        if note_type in ['lecture', 'seminar', 'conference']:
            # Use nlecture.py with RAW arguments
            nlecture_script = os.path.join(ZK_ROOT, "scripts", "nlecture.py")
            cmd = [
                "python3", nlecture_script,
                "--no-edit",
                "--subtype", "Lecture", 
                "--title", title_arg,
                "--date", date_arg,
                "--tags", tags_nlecture,
                "--output-dir", PROCESSED_DIR,
                "--author", author_raw,
                "--raw", raw_files_raw,
                "--description", description_raw
            ]
            if upstream_raw:
                cmd.extend(["--upstream", upstream_raw])
            if thinkers_nlecture:
                cmd.extend(["--mentioned-thinkers", thinkers_nlecture])
                
        elif note_type == 'literature':
            # Use zk new sources --template literature.md with ESCAPED arguments
            sanitized_author = slugify(author_raw)
            cmd = [
                ZK_BINARY, "new", 
                "--no-input",
                "--print-path", 
                "--template", "literature.md",
                "--title", title_arg,
                "--extra", f"author={author_zk}",
                "--extra", f"date={date_arg}",
                "--extra", f"tags={tags_zk}",
                "--extra", f"description={description_zk}",
                "--extra", f"raw={raw_files_zk}"
            ]
            
        else:
            # General / Default with ESCAPED arguments
            cmd = [
                ZK_BINARY, "new",
                "--no-input",
                "--print-path", 
                "--template", "default.md",
                "--title", title_arg,
                "--extra", f"tags={tags_zk}",
                "--extra", f"date={date_arg}",
                "--extra", f"description={description_zk}",
                "--extra", f"raw={raw_files_zk}"
            ]

        console.log(f"Creating {note_type} note: '[bold]{title_arg}[/bold]'...")
        
        note_path = None
        
        if args.dry_run:
            md_filename = f"{sanitized_title}.md"
            
            # Simulate paths
            if note_type in ['lecture', 'seminar', 'conference']:
                 note_path = os.path.join(PROCESSED_DIR, md_filename)
            else:
                 # Logic for non-lectures: Created in root/sources -> Moved to PROCESSED_DIR
                 initial_path = os.path.join(ZK_ROOT, "sources", md_filename) if note_type == 'literature' else os.path.join(ZK_ROOT, md_filename)
                 final_path = os.path.join(PROCESSED_DIR, md_filename)
                 console.log(f"[DRY RUN] Would move {initial_path} -> {final_path}")
                 note_path = final_path 

            console.log(f"[DRY RUN] Would execute: {' '.join(cmd)}")
            console.log(f"[DRY RUN] Final note path: {note_path}")
            
        else:
            # We need to capture output to find the path
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=ZK_ROOT)
            if result.returncode != 0:
                error_msg = result.stderr.strip()
                console.print(f"[bold red]Error creating note:[/bold red] {error_msg}")
                command_errors.append({
                    "title": title_arg,
                    "command": " ".join(cmd),
                    "error": error_msg
                })
                # Attempt to save partial content or log failure?
                # Ensure we don't crash the whole batch
                continue

            # Parsing logic
            if note_type in ['lecture', 'seminar', 'conference']:
                # nlecture print format
                match_moved = re.search(r'Moved to: (.+)', result.stdout)
                match_created = re.search(r'Created: (.+)', result.stdout)
                if match_moved: note_path = match_moved.group(1).strip()
                elif match_created: note_path = match_created.group(1).strip()
            else:
                # zk new output format with --print-path: just the path
                created_path = result.stdout.strip()
                if created_path and (os.path.exists(created_path) or os.path.exists(os.path.join(ZK_ROOT, created_path))):
                     # Resolve absolute path
                     abs_created_path = created_path if os.path.isabs(created_path) else os.path.join(ZK_ROOT, created_path)
                     
                     # Move to PROCESSED_DIR
                     if not os.path.exists(PROCESSED_DIR):
                         os.makedirs(PROCESSED_DIR)
                         
                     filename = os.path.basename(abs_created_path)
                     dest_path = os.path.join(PROCESSED_DIR, filename)
                     
                     try:
                         shutil.move(abs_created_path, dest_path)
                         console.log(f"Moved note to: [bold]{dest_path}[/bold]")
                         note_path = dest_path
                     except Exception as e:
                         console.print(f"[bold red]Error moving note:[/bold red] {e}")
                         note_path = abs_created_path # Fallback to original path
        
        if note_path:
            console.log(f"Note created at: [underline]{note_path}[/underline]")
            
            # Post-processing: specific to ensuring PDF filename matches Note filename
            if not args.dry_run and os.path.exists(note_path):
                try:
                    # Note stem (no extension)
                    note_stem = os.path.splitext(os.path.basename(note_path))[0]
                    
                    # Target PDF name
                    new_pdf_filename = f"{note_stem}.pdf"
                    new_pdf_path = os.path.join(PROCESSED_DIR, new_pdf_filename)
                    
                    if pdf_path != new_pdf_path:
                        # Rename PDF
                        if os.path.exists(pdf_path):
                            shutil.move(pdf_path, new_pdf_path)
                            console.log(f"Renamed PDF to match note: [bold]{new_pdf_filename}[/bold]")
                            
                            # Update note content (frontmatter `raw` link and any inline links)
                            # We need to read the file, replace `[[pdf_filename]]` with `[[new_pdf_filename]]`
                            with open(note_path, 'r') as f:
                                note_content_text = f.read()
                            
                            # Replace basename in content
                            # pdf_filename was the basename used in prompts/args
                            new_content = note_content_text.replace(f"[[{pdf_filename}]]", f"[[{new_pdf_filename}]]")
                            
                            with open(note_path, 'w') as f:
                                f.write(new_content)
                            console.log("Updated note link to new PDF name.")
                            
                            # Update variable for downstream (though mostly done)
                            pdf_filename = new_pdf_filename
                            pdf_path = new_pdf_path
                        else:
                             console.log(f"[yellow]Could not find original PDF {pdf_path} to rename.[/yellow]")

                except Exception as e:
                    console.print(f"[bold red]Error syncing PDF filename:[/bold red] {e}")

            # If not dry run, append content
            if not args.dry_run:
                try:
                    # Construct append content
                    additional_content = f"\n\n## Transcription\n{content}\n"
                    # Pass 2 content is just the transcription.
                    
                    with open(note_path, 'a') as f:
                        f.write(additional_content)
                    console.log("[green]Appended transcription.[/green]")
                    
                except Exception as e:
                     console.print(f"[bold red]Error appending content:[/bold red] {e}")
        else:
            if not args.dry_run:
                console.print("[bold red]Could not determine created file path.[/bold red]")
                console.print(result.stdout)
        
    console.rule("[bold green]Processing Complete[/bold green]")

    # Move processed images to trash
    console.print("\n[bold]Moving processed images to .trash...[/bold]")
    if not args.dry_run:
        moved_count = 0
        with console.status("Moving images...", spinner="dots"):
            for img_path in images:
                try:
                    filename = os.path.basename(img_path)
                    dest_path = os.path.join(TRASH_DIR, filename)
                    
                    # Handle potential duplicate names by appending timestamp
                    if os.path.exists(dest_path):
                        name, ext = os.path.splitext(filename)
                        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
                        dest_path = os.path.join(TRASH_DIR, f"{name}_{timestamp}{ext}")
                        
                    shutil.move(img_path, dest_path)
                    moved_count += 1
                except Exception as e:
                    console.print(f"[bold red]Error moving {img_path} to trash:[/bold red] {e}")
        
        console.print(f"[green]Moved {moved_count} images to .trash[/green]")
        final_trash_size = get_folder_size_str(TRASH_DIR)
        
        # Summary Panel
        summary_text = f"Final Trash Size: [bold]{final_trash_size}[/bold]"
        if all_warnings:
             summary_text += "\n\n[bold red]⚠️  WARNINGS:[/bold red]"
             for issue in all_warnings:
                 summary_text += f"\n- {issue}"
        else:
             summary_text += "\n\n[bold green]No Sequence Warnings.[/bold green]"
             
        console.print(Panel(summary_text, title="✅ Processing Summary", border_style="green"))

    else:
        console.print("[yellow][DRY RUN] Would move images to .trash[/yellow]")
        console.print(f"Final Trash Folder Size (Estimated): {trash_size} + processed images size")
        
        # Dry Run Summary
        summary_text = f"Final Trash Size (Est): {trash_size}"
        if all_warnings:
             summary_text += "\n\n[bold red]⚠️  WARNINGS:[/bold red]"
             for issue in all_warnings:
                 summary_text += f"\n- {issue}"
        
        console.print(Panel(summary_text, title="🚧 Dry Run Summary", border_style="yellow"))

    # Command Errors Summary (Always print if errors exist)
    if command_errors:
        console.print("\n" + "="*40)
        console.print("[bold red]❌ COMMAND ERRORS SUMMARY:[/bold red]")
        for err in command_errors:
             p = Panel(
                 f"[bold]Command:[/bold] {err['command']}\n[bold]Error:[/bold] {err['error']}",
                 title=f"[bold]Failed: {err['title']}[/bold]",
                 border_style="red"
             )
             console.print(p)
        console.print("="*40 + "\n")

if __name__ == "__main__":
    main()
