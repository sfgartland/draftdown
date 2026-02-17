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
from datetime import datetime
from zk_utils import ZK_ROOT, slugify, load_env

# Load .env from ZK_ROOT or current directory
load_env(os.path.join(ZK_ROOT, ".env"))

# Configuration
INBOX_DIR = os.path.join(ZK_ROOT, "inbox/handnotes")
PROCESSED_DIR = os.path.join(ZK_ROOT, "inbox/processednotes")
# Using Gemini 3 Pro via OpenRouter
MODEL = "google/gemini-pro-1.5" # Using 1.5 Pro as 3 might be preview/unknown alias, checking user request "gemini 3 pro". 
# OpenRouter alias for Gemini 1.5 Pro is usually google/gemini-pro-1.5 or google/gemini-flash-1.5
# User specifically asked for "gemini 3 pro". I will try "google/gemini-exp-1206" or similar if known, but "google/gemini-2.0-flash-001" is the latest stable. 
# actually "google/gemini-2.0-pro-exp-02-05" might be available.
# I will stick to a known working model alias or try to find the specific one. 
# "gemini 3 pro" might be a typo for "gemini 1.5 pro" or user knows something I don't about a v3.
# I will use "google/gemini-2.0-pro-exp-02-05:free" if available or fallback to "google/gemini-2.0-flash-001".
# SAFEST: "google/gemini-2.0-flash-001" (Flash 2 is very capable) or "google/gemini-pro-1.5"
# I will use "google/gemini-2.0-pro-exp-02-05:free" as it is the most powerful current experimental, often called "Gemini Advanced" or next gen.
# Actually, let's use a standard alias and make it configurable.
MODEL_NAME = os.environ.get("OPENROUTER_MODEL", "google/gemini-3-pro-preview")

API_KEY = os.environ.get("OPENROUTER_API_KEY")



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
        print(f"HTTP Error: {e.code} {e.reason}")
        print(e.read().decode('utf-8'))
        return None
    except Exception as e:
        print(f"Error calling API: {e}")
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
        except Exception as e:
            print(f"Error creating PDF: {e}")
            return False
    return True

def get_zk_tags():
    """Fetch valid tags from zk."""
    try:
        # Try JSON format first
        result = subprocess.run(
            ["zk", "tag", "list", "--format", "json"],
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
            ["zk", "tag", "list", "--quiet"],
            capture_output=True, text=True, cwd=ZK_ROOT
        )
        if result.returncode == 0:
            return [line.strip() for line in result.stdout.splitlines() if line.strip()]
            
    except Exception as e:
        print(f"Warning: Could not fetch tags: {e}")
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
        
    # Get valid tags
    valid_tags = get_zk_tags()
    print(f"Loaded {len(valid_tags)} tags from zk.")
    
    # Get Schedules Context
    schedules_context = get_schedules_context()
    if schedules_context:
        print(f"Loaded schedules context ({len(schedules_context)} chars).")

    # 1. Find images
    image_extensions = ['*.jpg', '*.jpeg', '*.png', '*.webp']
    images = []
    for ext in image_extensions:
        images.extend(glob.glob(os.path.join(INBOX_DIR, ext)))
        # case insensitive? glob is usually case sensitive on linux
        images.extend(glob.glob(os.path.join(INBOX_DIR, ext.upper())))
    
    if not images:
        print("No images found in inbox.")
        return
        
    images.sort()
    print(f"Found {len(images)} images. Processing...")

    # 2. Pass 1: Transcription and Segmentation
    prompt_pass1 = """
    Analyze these handwritten notes. 
    1. Transcribe the text into Markdown, preserving structure (headers, lists, etc).
    2. IMPORTANT: Structure the text as PARAGRAPHS by default. Only use lists if explicitly present.
    3. ESCAPING: If the text contains square brackets [...] that are NOT links/wikilinks (e.g. "He said [sic]..."), you MUST escape them like \\[sic\\]. 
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
    
    print("Sending images to LLM (Pass 1)...")
    
    if args.dry_run:
        print("[DRY RUN] Mocking API Response 1")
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
            print("Failed to get response from Pass 1.")
            return

        try:
            # Clean up potential markdown formatting if model ignored instruction
            cleaned_response_1 = response_1.replace('```json', '').replace('```', '')
            data_pass1 = json.loads(cleaned_response_1)
        except json.JSONDecodeError:
            print("Error decoding JSON from Pass 1.")
            print("Response was:", response_1)
            return

    # 3. Process each note
    for i, note in enumerate(data_pass1.get('notes', [])):
        print(f"\nProcessing Note {i+1}...")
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
                print(f"Warning: LLM referenced unknown image {img_name}")
                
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
        2. Generate tags (comma separated). IMPORTANT: BE CONSERVATIVE. Only include tags that are strictly relevant to the core topic. Prefer tags from the Valid Tags list.
        3. Determine type: "seminar", "conference", or "lecture".
        4. List wikilinks to thinkers/authors mentioned (e.g. [[Kant]], [[Hegel]]).
        5. Extract the DATE written in the note (e.g. "Oct 27, 2023" or "27/10/23"). Format strictly as YYYY-MM-DD. If NO date is written in the note itself, return null.
        6. Generate a sanitized title for the filename.
        7. Identify the 'upstream' class or event this note belongs to based on the provided Schedules/Context. If none matches or context is missing, return null or empty string.
        8. Extract the Speaker/Author of the lecture/content if explicitly mentioned. Default to "Unknown".
        
        Return JSON:
        {{
            "description": "...",
            "tags": ["tag1", "tag2"],
            "type": "lecture", 
            "wikilinks": ["[[Thinker]]"],
            "date": "YYYY-MM-DD" or null,
            "title": "Title of Note",
            "sanitized_title": "title-of-note",
            "upstream": "[[Course Name]]" or null,
            "author": "Speaker Name"
        }}
        """
        
        print("Refining Metadata (Pass 2)...")
        
        if args.dry_run:
             print("[DRY RUN] Mocking API Response 2")
             metadata = {
                 "description": "A test note description.",
                 "tags": ["test"],
                 "type": "lecture",
                 "wikilinks": ["[[Test Thinker]]"],
                 "date": "2023-11-15",
                 "title": "Test Note Title",
                 "sanitized_title": "test-note-title",
                 "upstream": "[[Test Course]]"
             }
        else:
            response_2 = call_llm(prompt_pass2, response_format={"type": "json_object"})
            
            if not response_2:
                print("Failed Pass 2. Skipping.")
                continue
                
            try:
                cleaned_response_2 = response_2.replace('```json', '').replace('```', '')
                metadata = json.loads(cleaned_response_2)
            except json.JSONDecodeError:
                print("Error decoding JSON from Pass 2.")
                continue
            
        # 4. Generate PDF
        sanitized_title = slugify(metadata.get('sanitized_title', f'note-{i}'))
        pdf_filename = f"{sanitized_title}.pdf"
        pdf_path = os.path.join(PROCESSED_DIR, pdf_filename)
        
        if full_note_img_paths:
            print(f"Generating PDF: {pdf_filename}")
            if create_pdf(full_note_img_paths, pdf_path):
                print("PDF created.")
            else:
                print("PDF creation failed.")
        else:
            print("No images mapped to this note, skipping PDF.")

        # 5. Create ZK Note
        # Prepare data for YAML dump
        
        # 5. Create ZK Note using nlecture.py
        # Prepare arguments for nlecture.py
        
        # Tags: comma separated string
        # metadata.get('tags') returns a list.
        tags_arg = ", ".join(metadata.get('tags', []))
        
        # Wikilinks (Mentioned Thinkers): comma separated
        # nlecture.py now accepts --mentioned-thinkers as strings (wikilinks)
        thinkers_arg = ", ".join(metadata.get('wikilinks', []))
        
        # Date
        date_arg = metadata.get('date') or datetime.now().strftime('%Y-%m-%d')
        
        # Upstream
        upstream_arg = metadata.get('upstream') or ""
        
        # Title
        title_arg = metadata.get('title')
        
        # Type (subtype)
        type_arg = metadata.get('type', 'Lecture') # Default to Lecture
        
        # Author? Handnotes imply *I* (Severin) am the author usually, or the speaker?
        # "nlecture.py" usually expects the Speaker/Author of the content.
        # But we don't extract "Author" from the note metadata explicitly (Pass 2 prompt doesn't ask for Author field).
        # We might need to ask for "Author/Speaker" in Pass 2.
        # PROMPT REFINEMENT: Explicitly ask for Speaker/Author?
        # Or just use "Unknown" or the User.
        # User said "type of lecture: seminar, conference, lecture". 
        # Usually lecture notes have a speaker.
        # For now, I'll default to "Unknown" or explicitly add Author extraction to Pass 2 if needed.
        # But wait, `nlecture.py` requires an author.
        # I'll add "author" to Pass 2 metadata extraction quickly or default to "Unknown".
        # Better: I will assume the user (Severin Gartland) is the author of the *note*, but the content is by someone else?
        # nlecture usually tracks the source author.
        # Let's add "author" to the prompt, defaulting to "Unknown".
        
        # Updated prompt gets 'author'
        author_arg = metadata.get('author', 'Unknown')
        
        # Description -> Abstract? nlecture doesn't seem to have description flag in my refactor?
        # I added basic flags. I should check if I missed description.
        # nlecture.py refactor didn't explicit description flag. 
        # I can append it to the content?
        
        # raw images -> nlecture doesn't handle images flag explicitly, but I can append them to content.
        # nlecture logic: "lines = f.readlines() ... new_lines ... final_content ... with open(path, 'w')".
        # I can write the content myself AFTER nlecture creates the file?
        # nlecture supports `--no-edit`.
        
        # Strategy:
        # 1. Call nlecture.py to create the skeleton note in PROCESSED_DIR
        # 2. Append the actual transcription content + description + images manually + extracted fields not supported by nlecture CLI.
        
        # raw images (PDF)
        raw_arg = f"[[{pdf_filename}]]"
        
        # description
        description_arg = metadata.get('description', '')
        
        nlecture_script = os.path.join(ZK_ROOT, "scripts", "nlecture.py")
        cmd = [
            "python3", nlecture_script,
            "--no-edit",
            "--subtype", type_arg,
            "--title", title_arg,
            "--date", date_arg,
            "--tags", tags_arg,
            "--output-dir", PROCESSED_DIR,
            "--author", author_arg,
            "--raw", raw_arg,
            "--description", description_arg
        ]
        
        if upstream_arg:
            cmd.extend(["--upstream", upstream_arg])
            
        if thinkers_arg:
            cmd.extend(["--mentioned-thinkers", thinkers_arg])
            
        print(f"Calling nlecture.py for '{title_arg}'...")
        if args.dry_run:
            print(" ".join(cmd))
            # Simulate creation for dry run content append?
            md_filename = f"{sanitized_title}.md"
            md_path = os.path.join(PROCESSED_DIR, md_filename)
            print(f"[DRY RUN] Would append content to {md_path}")
        else:
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=ZK_ROOT)
            if result.returncode != 0:
                print(f"Error calling nlecture.py: {result.stderr}")
                continue
                
            # Parse output to find created file path
            # nlecture prints "Created: /path/to/file.md" and optionally "Moved to: /new/path"
            # We must prefer "Moved to" if it exists.
            
            match_moved = re.search(r'Moved to: (.+)', result.stdout)
            match_created = re.search(r'Created: (.+)', result.stdout)
            
            note_path = None
            if match_moved:
                note_path = match_moved.group(1).strip()
            elif match_created:
                note_path = match_created.group(1).strip()
                
            if note_path:
                print(f"Note created/moved at: {note_path}")
                
                # Append Transcription Content
                try:
                    with open(note_path, 'r') as f:
                        existing_content = f.read()
                    
                    # Construct append content
                    # Note: raw images link AND description are now in frontmatter.
                    additional_content = f"\n\n## Content\n{content}\n"
                    
                    with open(note_path, 'a') as f:
                        f.write(additional_content)
                        
                    print("Appended content.")
                    
                except Exception as e:
                    print(f"Error appending content: {e}")
            else:
                 print("Could not determine created file path from nlecture output.")
                 print(result.stdout)
        
    print("\nProcessing Complete.")

if __name__ == "__main__":
    main()
