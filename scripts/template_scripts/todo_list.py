"""
todo_list.py — Self-editing todo list template script.

Moves checked markdown tasks to a '## Finished' section, 
preserving their original sub-heading structure.
"""

import re
from datetime import datetime

def render(*args, block_content: str | None = None, **kwargs) -> str:
    if not block_content:
        # If the block is empty, provide a basic structure
        return "- [ ] "

    lines = block_content.splitlines()
    
    # Find the "## Finished" section
    finished_idx = -1
    for i, line in enumerate(lines):
        if line.strip() == "## Finished":
            finished_idx = i
            break
            
    if finished_idx != -1:
        main_part = lines[:finished_idx]
        finished_part = lines[finished_idx+1:]
    else:
        main_part = lines
        finished_part = []
    
    new_main_part = []
    current_heading = None
    tasks_to_move = [] # list of (task_text, heading_text)
    
    # Regex for tasks: matches - [x] or - [X]
    task_re = re.compile(r"^(\s*)-\s+\[[xX]\]\s+(.*)$")
    # Regex for headings: matches # Heading, ## Heading, etc.
    heading_re = re.compile(r"^(#+)\s+(.*)$")

    for line in main_part:
        h_match = heading_re.match(line)
        if h_match:
            current_heading = h_match.group(2).strip()
            new_main_part.append(line)
            continue
            
        t_match = task_re.match(line)
        if t_match:
            task_text = t_match.group(2).strip()
            # If it already has a timestamp, we might still want to move it 
            # if it's in the main part.
            tasks_to_move.append((task_text, current_heading))
            continue
        
        new_main_part.append(line)

    if not tasks_to_move:
        # No new tasks to move, return original content (cleaned up)
        return block_content.strip()

    # Process tasks_to_move
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # We want to insert tasks into finished_part
    # For each task, find its heading in finished_part or create it.
    
    for task_text, heading in tasks_to_move:
        # Clean existing timestamp if present to avoid nesting them
        clean_task_text = re.sub(r"\s*\(finished:.*?\)$", "", task_text).strip()
        formatted_task = f"- [x] {clean_task_text} (finished: {timestamp})"
        
        if heading:
            # Look for "### Heading" in finished_part
            # We use ### to distinguish from the main ## Finished heading
            target_heading = f"### {heading}"
            h_idx = -1
            for i, fline in enumerate(finished_part):
                if fline.strip() == target_heading:
                    h_idx = i
                    break
            
            if h_idx != -1:
                # Heading exists. Insert the task after the heading.
                # To keep it "ordered", we could append at the end of this heading's section.
                # Let's find the end of this section (until next heading or end)
                insert_pos = h_idx + 1
                while insert_pos < len(finished_part) and not heading_re.match(finished_part[insert_pos]):
                    insert_pos += 1
                finished_part.insert(insert_pos, formatted_task)
            else:
                # Heading doesn't exist. Append it and the task.
                if finished_part and finished_part[-1].strip():
                    finished_part.append("") # Spacer
                finished_part.append(target_heading)
                finished_part.append(formatted_task)
        else:
            # No heading, just append to the end of finished_part or before the first sub-heading
            # For simplicity, append at the beginning of finished_part before any sub-headings
            insert_pos = 0
            while insert_pos < len(finished_part) and not heading_re.match(finished_part[insert_pos]):
                insert_pos += 1
            finished_part.insert(insert_pos, formatted_task)

    # Reconstruct the block
    # Clean up multiple blank lines
    
    def cleanup_lines(lst):
        res = []
        for i, line in enumerate(lst):
            if i > 0 and not line.strip() and not res[-1].strip():
                continue
            res.append(line)
        return res

    final_main = cleanup_lines(new_main_part)
    final_finished = cleanup_lines(finished_part)
    
    result_lines = []
    result_lines.extend(final_main)
    
    # Ensure there is a blank line before ## Finished if main part is not empty
    if result_lines and result_lines[-1].strip():
        result_lines.append("")
    
    result_lines.append("## Finished")
    result_lines.extend(final_finished)
    
    return "\n".join(result_lines).strip()
