
import os
import subprocess
import json
import re
import unicodedata
from iterfzf import iterfzf

# Configuration
ZK_ROOT = os.path.expanduser("~/Study/_Zettlekasten")
SOURCES_DIR = os.path.join(ZK_ROOT, "sources")
ZK_BINARY = os.environ.get("ZK_BINARY", "zk")

def get_recent_tags():
    """Fetch tags from zk, sorted by most recently modified note."""
    try:
        # Get notes sorted by modified time, as JSON
        result = subprocess.run(
            [ZK_BINARY, "list", "--sort", "modified-", "--format", "json", "--limit", "500"],
            capture_output=True,
            text=True,
            cwd=ZK_ROOT
        )
        if result.returncode != 0:
            return []
            
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            return []
        
        # Extract tags, preserving order (recent first)
        seen = set()
        recent_tags = []
        for note in data:
            for tag in note.get('tags', []):
                if tag not in seen:
                    recent_tags.append(tag)
                    seen.add(tag)
        return recent_tags
    except Exception as e:
        print(f"Warning: Could not fetch recent tags: {e}")
        return []

def select_tags(recent_tags=None):
    """Interactive tag selection using iterfzf."""
    if recent_tags is None:
        recent_tags = get_recent_tags()
        
    print("Select tags (TAB to multi-select, type new ones (comma-separated)):")
    selected_tags = iterfzf(recent_tags, multi=True, print_query=True, __extra__=["--height=40%", "--layout=reverse"])
    
    final_tags = []
    if isinstance(selected_tags, tuple):
        query, selections = selected_tags
        if selections:
            # If multiple selections, user explicitly used TAB. Keep all.
            if len(selections) > 1:
                final_tags.extend(selections)
            # If single selection:
            # - If query is empty, user selected/navigated to it. Keep it.
            # - If query is NOT empty:
            #   - If selection matches query exactly, keep it.
            #   - If selection is just a fuzzy match, assume user wants NEW tag (query).
            else: # len(selections) == 1
                sel = selections[0]
                if not query:
                    final_tags.append(sel)
                else:
                    if sel == query:
                        final_tags.append(sel)
                    else:
                        # User typed something that fuzzy-matched 'sel' but isn't 'sel'.
                        # User wants the NEW tag. Discard 'sel'.
                        pass
        
        # Always add the query as a new tag if present
        if query:
            for t in query.split(','):
                t = t.strip()
                if t and t not in final_tags:
                    final_tags.append(t)
    elif isinstance(selected_tags, list):
        final_tags = selected_tags
    elif isinstance(selected_tags, str):
        final_tags = [selected_tags]
        
    return final_tags

def format_tags_for_frontmatter(tags):
    """Format tags list into a string for frontmatter (quoted, comma-separated)."""
    return ", ".join([f"\"#{t.strip()}\"" for t in tags])

def finalize_field(name, current_val, suggestions=None, prompt_prefix="", multi=False):
    """
    Prompt user to finalize a field value using iterfzf.
    - `current_val` is the default query.
    - `multi`: If True, allows multiple selections (TAB).
    - Returns the final string value (joined by commas if multi).
    """
    candidate_list = list(suggestions) if suggestions is not None else []
    if not candidate_list and not current_val:
        res = input(f"{name}: ").strip()
        if multi:
            return [v.strip() for v in res.split(',') if v.strip()]
        return res

    if current_val and current_val not in candidate_list:
        candidate_list.insert(0, current_val)
    
    extra_args = [
        "--print-query", 
        "--height=20%", 
        "--layout=reverse", 
        f"--prompt={prompt_prefix}> "
    ]
    
    print(f"Select or type {name} (TAB to multi-select if enabled):")
    try:
        result = iterfzf(candidate_list, 
                        multi=multi,
                        query=str(current_val),
                        __extra__=extra_args)
    except Exception as e:
        print(f"Selection failed, falling back to text input: {e}")
        raw_input = input(f"{name}: ").strip()
        if multi:
            # If multi-selection is expected, split by comma
            return [v.strip() for v in raw_input.split(',') if v.strip()]
        return raw_input
    
    final_values = []
    if isinstance(result, tuple):
        query, selections = result
        if selections:
            if isinstance(selections, list):
                final_values.extend([s.strip() for s in selections if s and s.strip()])
            elif isinstance(selections, str):
                if selections.strip():
                    final_values.append(selections.strip())
        
        if query and query.strip():
            # If user typed something and didn't select it, treat it as names separated by commas
            typed_vals = [qv.strip() for qv in query.split(',') if qv.strip()]
            for qv in typed_vals:
                if qv not in final_values:
                    final_values.append(qv)
                    
    elif isinstance(result, list):
        final_values = [s.strip() for s in result if s and s.strip()]
    elif isinstance(result, str):
        # If it's a string, it might contain multiple names separated by comma
        final_values = [s.strip() for s in result.split(',') if s.strip()]
    else:
        final_values = [str(current_val)] if current_val else []

    # Final cleanup
    final_values = [v for v in final_values if v and str(v).lower() != "null"]

    if multi:
        return final_values
    return final_values[0] if final_values else ""

def _parse_kv_name(s):
    """
    Parse BibLaTeX given=/family= KV-format name strings such as
    'given=First, family=Last, prefix=von'.
    Returns a 'First [prefix] Last' string, or None if the input is not KV format.
    """
    if 'given=' not in s and 'family=' not in s:
        return None
    # Split on commas that precede a key= token (e.g. ', family=')
    chunks = re.split(r',\s*(?=[a-zA-Z]+=)', s)
    parts = {}
    for chunk in chunks:
        if '=' in chunk:
            k, v = chunk.split('=', 1)
            parts[k.strip()] = v.strip()
    first = parts.get('given', '')
    last = parts.get('family', '')
    prefix = parts.get('prefix', '')
    full = ' '.join(filter(None, [first, prefix, last]))
    return full or None


def normalize_authors(s):
    """
    Clean author strings to 'First Last' format, joined by ' and ' for multiple authors.
    Handles:
      - BibLaTeX 'given=First, family=Last' KV format
      - 'Last, First' comma format
      - Multiple authors separated by ' and ' or ';'
    """
    if not s: return "Unknown"
    s = str(s).replace('{', '').replace('}', '').strip()

    parts = s.split(' and ')
    if len(parts) == 1 and '., ' in s:
        parts = [p + '.' for p in s.split('., ')]
        if parts[-1].endswith('..'): parts[-1] = parts[-1][:-1]
    elif len(parts) == 1 and ';' in s:
        parts = s.split(';')

    normalized = []
    for p in parts:
        p = p.strip()
        kv = _parse_kv_name(p)
        if kv:
            normalized.append(kv)
        elif ',' in p:
            try:
                last, first = p.split(',', 1)
                normalized.append(f"{first.strip()} {last.strip()}")
            except Exception:
                normalized.append(p)
        else:
            normalized.append(p)

    return ' and '.join(normalized)

def get_zk_notes(notebook_dir=ZK_ROOT, match=None, extra_args=None):
    """Wrapper for zk list to get notes as JSON."""
    cmd = [ZK_BINARY, "list", "--notebook-dir", notebook_dir, "--format", "json"]
    if match:
        cmd.extend(["--match", match])
    if extra_args:
        cmd.extend(extra_args)
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"Error listing notes: {e}")
    return []

def extract_metadata_from_notes(notes, field):
    """Extract unique values for a specific metadata field from a list of notes."""
    values = set()
    for note in notes:
        val = note.get(field)
        if val:
            if isinstance(val, list):
                values.update(val)
            else:
                values.add(str(val))
    return sorted(list(values))

def escape_zk_arg(s):
    """Escape arguments for zk command line extras (handling commas)."""
    return str(s).replace(',', '\\,')

def sanitize_filename_part(s):
    """Replace slashes and other dangerous characters for filenames."""
    if not s: return ""
    return str(s).replace('/', '-').replace('\\', '-').replace(':', '-')

def format_wikilinks_for_frontmatter(items):
    """Format list of strings as a multi-line block list for YAML frontmatter."""
    if not items: return ""
    return "\n" + "\n".join([f"  - [[{item.strip()}]]" for item in items])

def format_author_string(items):
    """Format list of names into a natural string: 'A, B and C'."""
    if not items: return ""
    if len(items) == 1: return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]

def slugify(text):
    """Create a URL-safe slug from text, handling Unicode and special characters."""
    if not text:
        return ""
    # Normalize unicode characters to decompose into base + combining chars
    text = unicodedata.normalize('NFKD', str(text))
    # Convert to lowercase and strip whitespace
    text = text.lower().strip()
    # Remove non-ascii characters (optional, but safer for filenames)
    text = text.encode('ascii', 'ignore').decode('ascii')
    # Replace non-alphanumeric (and non-dash/underscore) characters with space
    text = re.sub(r'[^a-z0-9\-_ ]', ' ', text)
    # Replace sequences of whitespace/dashes/underscores with a single dash
    text = re.sub(r'[\s\-_]+', '-', text).strip('-')
    return text

def load_env(filepath):
    """Load environment variables from a .env file."""
    if not os.path.exists(filepath):
        return
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                # Remove quotes if present
                if (value.startswith('"') and value.endswith('"')) or \
                   (value.startswith("'") and value.endswith("'")):
                    value = value[1:-1]
                os.environ[key] = value
