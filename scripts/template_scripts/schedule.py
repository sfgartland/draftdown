import os
import re
import subprocess
import json
from datetime import datetime, timedelta
import bibtexparser

# Vault root: two levels up from template_scripts/
VAULT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ADMIN_DIR = os.path.join(VAULT_ROOT, "admin")
BIB_PATH = os.path.expanduser("~/ku_leuven_library.bib")

def get_val(entry, field_name, default=''):
    """Robustly extract value from bibtexparser entry (handles v2 Field objects)."""
    val = entry.get(field_name)
    if val is None:
        return default
    # bibtexparser v2 returns a Field object with .value attribute
    if hasattr(val, 'value'):
        return str(val.value).strip()
    return str(val).strip()

def parse_ics(file_path):
    """Simple ICS parser to extract VEVENT summaries, locations, and start times."""
    events = []
    current_event = None
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except Exception:
        return []
        
    # Unfolding lines (ICS standard: lines starting with space or tab are continuations)
    unfolded_lines = []
    for line in lines:
        if (line.startswith(' ') or line.startswith('\t')) and unfolded_lines:
            unfolded_lines[-1] = unfolded_lines[-1].rstrip('\r\n') + line[1:]
        else:
            unfolded_lines.append(line)
            
    for line in unfolded_lines:
        line = line.strip()
        if not line: continue
        
        if line == "BEGIN:VEVENT":
            current_event = {}
        elif line == "END:VEVENT":
            if current_event:
                events.append(current_event)
            current_event = None
        elif current_event is not None:
            if ":" in line:
                key_part, value = line.split(":", 1)
                key = key_part.split(";")[0]
                current_event[key] = value
                
    return events

def parse_dt(dt_str):
    """Parse ICS datetime strings: YYYYMMDDTHHMMSSZ or YYYYMMDDTHHMMSS or YYYYMMDD"""
    dt_str = dt_str.strip()
    try:
        if dt_str.endswith('Z'):
            return datetime.strptime(dt_str, "%Y%m%dT%H%M%SZ")
        elif 'T' in dt_str:
            return datetime.strptime(dt_str, "%Y%m%dT%H%M%S")
        else:
            return datetime.strptime(dt_str, "%Y%m%d")
    except ValueError:
        return None

def normalize_name(name):
    """Normalize names for comparison (e.g., 'Jan Opsomer' or 'Opsomer, Jan' -> 'opsomer jan')."""
    if not name: return ""
    name = name.lower().replace(",", "").replace(".", "").strip()
    parts = name.split()
    if not parts: return ""
    return " ".join(sorted(parts))

def load_bib():
    """Load the BibTeX library."""
    if not os.path.exists(BIB_PATH):
        return []
    try:
        return bibtexparser.parse_file(BIB_PATH).entries
    except Exception:
        return []

def get_existing_notes():
    """Map citation keys to (title, filename) for existing notes in the vault."""
    notes_mapping = {}
    try:
        sources_path = os.path.join(VAULT_ROOT, "sources")
        cmd = [
            "zk", "list", sources_path,
            "--format", "json",
            "--notebook-dir", VAULT_ROOT
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            for note in data:
                cite_key = note.get("metadata", {}).get("citation_key")
                if cite_key:
                    if isinstance(cite_key, list):
                         cite_key = cite_key[0] # Handle array case
                    cite_key = str(cite_key).replace("[", "").replace("]", "").replace("'", "").replace('"', "").strip()
                    notes_mapping[cite_key] = {
                        "title": note.get("metadata", {}).get("title") or note.get("title", "Untitled"),
                        "filename": os.path.splitext(os.path.basename(note.get("path", "")))[0]
                    }
    except Exception as e:
        pass
    return notes_mapping

def strip_course_code(text):
    """Remove course codes like W0Q17a or W0R05a from text."""
    return re.sub(r'\bW\w{5}\b', '', text).strip()

def find_bib_entry(bib_entries, event_date, teacher):
    """Try to find a BibTeX entry matching the date and teacher."""
    if not bib_entries or not teacher:
        return None
        
    date_str = event_date.strftime("%Y-%m-%d")
    norm_teacher = normalize_name(teacher)
    
    # First pass: Exact date and teacher match
    for entry in bib_entries:
        entry_date = get_val(entry, "date")
        if date_str in entry_date:
            author = get_val(entry, "author") or get_val(entry, "namea")
            if norm_teacher in normalize_name(author):
                return entry
                
    # Second pass: Fuzzy teacher match
    teacher_parts = norm_teacher.split()
    if len(teacher_parts) > 0:
        for entry in bib_entries:
            entry_date = get_val(entry, "date")
            if date_str in entry_date:
                author = normalize_name(get_val(entry, "author") or get_val(entry, "namea"))
                if any(part in author for part in teacher_parts):
                    return entry
                    
    return None

def render(*args, **kwargs) -> str:
    """Main render function called by the template watcher."""
    now = datetime.now()
    
    start_prev = now - timedelta(days=7)
    end_next = now + timedelta(days=7)
    
    all_events = []
    if os.path.isdir(ADMIN_DIR):
        for f in os.listdir(ADMIN_DIR):
            if (f.startswith("schedule_") or f.startswith("schedule-")) and f.endswith(".ics"):
                path = os.path.join(ADMIN_DIR, f)
                all_events.extend(parse_ics(path))
            
    bib_entries = load_bib()
    notes_mapping = get_existing_notes()
    
    upcoming = []
    previous = []
    
    for event in all_events:
        dt_start_str = event.get("DTSTART")
        if not dt_start_str: continue
        
        dt_start = parse_dt(dt_start_str)
        if not dt_start: continue
        
        summary = event.get("SUMMARY", "Unknown Class").replace("\\,", ",").replace("\\;", ";")
        location = event.get("LOCATION", "No Location").replace("\\,", ",").replace("\\;", ";")
        
        # Extract teacher
        teacher = ""
        summary_parts = summary.split(",")
        if len(summary_parts) > 1:
            teacher_candidate = summary_parts[1].strip()
            if not any(x in teacher_candidate.lower() for x in ["college", "practicum", "session"]):
                teacher = teacher_candidate
            elif len(summary_parts) > 2:
                teacher = summary_parts[2].strip()

        bib_entry = find_bib_entry(bib_entries, dt_start, teacher)
        
        event_info = {
            "start": dt_start,
            "summary": summary,
            "location": location,
            "bib_entry": bib_entry
        }
        
        if now <= dt_start <= end_next:
            upcoming.append(event_info)
        elif start_prev <= dt_start < now:
            previous.append(event_info)
            
    upcoming.sort(key=lambda x: x["start"])
    previous.sort(key=lambda x: x["start"], reverse=True)
    
    output = []
    
    def format_entry(ev):
        time_str = ev["start"].strftime("%H:%M")
        
        # 1. Extract and Strip Title
        raw_title = ev["summary"].split(",")[0].strip()
        clean_title = strip_course_code(raw_title)
        
        # 2. Match Note/Bib Key
        bib_key = ""
        display_title = clean_title
        
        if ev["bib_entry"]:
            bib_key = ev["bib_entry"].key
            # Use BibTeX title if available
            bib_title = get_val(ev["bib_entry"], "title")
            if bib_title:
                display_title = bib_title.replace("{", "").replace("}", "")

        # 3. Determine cite suffix / wikilink
        if bib_key and bib_key in notes_mapping:
            note_info = notes_mapping[bib_key]
            link_text = note_info["filename"]
            cite_suffix = f" [[{link_text}]]"
        elif bib_key:
            cite_suffix = f" cite key: @[{bib_key}]"
        else:
            cite_suffix = ""

        return f"- **{time_str}**: {display_title}{cite_suffix} (@ {ev['location']})"

    output.append("### Upcoming Classes (Next 7 Days)")
    if upcoming:
        current_day = None
        for ev in upcoming:
            day_str = ev["start"].strftime("%A, %b %d")
            if day_str != current_day:
                output.append(f"\n**{day_str}**")
                current_day = day_str
            output.append(format_entry(ev))
    else:
        output.append("- No upcoming classes in the next 7 days.")
        
    output.append("\n### Previous Classes (Last 7 Days)")
    if previous:
        current_day = None
        for ev in previous:
            day_str = ev["start"].strftime("%A, %b %d")
            if day_str != current_day:
                output.append(f"\n**{day_str}**")
                current_day = day_str
            output.append(format_entry(ev))
    else:
        output.append("- No previous classes in the last 7 days.")
        
    return "\n".join(output)
