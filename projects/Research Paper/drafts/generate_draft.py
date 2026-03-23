import subprocess
import os
import sys
from datetime import datetime

def run_command(command, capture_output=True):
    try:
        result = subprocess.run(command, shell=True, capture_output=capture_output, text=True, check=True)
        return result.stdout.strip() if capture_output else None
    except subprocess.CalledProcessError as e:
        if capture_output:
            print(f"Error running command: {command}")
            print(f"Stderr: {e.stderr}")
        return None

def get_git_history(file_path):
    # Find path relative to git root
    git_root = run_command("git rev-parse --show-toplevel")
    current_abs_path = os.path.abspath(file_path)
    rel_path_to_git_root = os.path.relpath(current_abs_path, git_root)

    history = []

    # 1. Check for uncommitted changes
    diff_check = run_command(f'git diff HEAD -- "{file_path}"')
    if diff_check:
        # Get current word count
        with open(file_path, 'r') as f:
            content = f.read()
            word_count = len(content.split())
        
        # Calculate diff stats from HEAD
        added = 0
        removed = 0
        cmd = f'git diff --word-diff=porcelain HEAD -- "{file_path}"'
        diff_output = run_command(cmd)
        if diff_output:
            for d_line in diff_output.split('\n'):
                if d_line.startswith('+') and not d_line.startswith('+++'):
                    added += len(d_line[1:].split())
                elif d_line.startswith('-') and not d_line.startswith('---'):
                    removed += len(d_line[1:].split())
        
        now = datetime.now()
        history.append({
            'hash': 'Working Copy',
            'date': now.strftime('%d %b %Y'),
            'time': now.strftime('%H:%M'),
            'message': '[UNCOMMITTED CHANGES]',
            'word_count': word_count,
            'added': added,
            'removed': removed
        })

    # 2. Get history from git log
    log_output = run_command(f'git log --follow --format="%h|%p|%ai|%s" {file_path}')
    if log_output:
        lines = log_output.split('\n')
        for line in lines:
            if not line: continue
            parts = line.split('|', 3)
            commit_hash = parts[0]
            parents = parts[1].split(' ')
            parent_hash = parents[0] if (len(parents) > 0 and parents[0]) else None
            full_date = parts[2]
            message = parts[3]
            
            # Format date and time
            raw_date = full_date.split(' ')[0]
            try:
                dt = datetime.strptime(raw_date, '%Y-%m-%d')
                date_part = dt.strftime('%d %b %Y')
            except:
                date_part = raw_date
            time_part = full_date.split(' ')[1][:5] # HH:MM
            
            # Get total word count at that commit
            content = run_command(f'git show {commit_hash}:"{rel_path_to_git_root}"')
            word_count = len(content.split()) if content is not None else 0
            
            # Calculate diff stats
            added = 0
            removed = 0
            if parent_hash:
                cmd = f'git diff --word-diff=porcelain {parent_hash} {commit_hash} -- "{file_path}"'
                diff_output = run_command(cmd)
                if diff_output:
                    for d_line in diff_output.split('\n'):
                        if d_line.startswith('+') and not d_line.startswith('+++'):
                            added += len(d_line[1:].split())
                        elif d_line.startswith('-') and not d_line.startswith('---'):
                            removed += len(d_line[1:].split())
            else:
                # First commit, all words are added
                added = word_count

            history.append({
                'hash': commit_hash,
                'date': date_part,
                'time': time_part,
                'message': message,
                'word_count': word_count,
                'added': added,
                'removed': removed
            })
    return history

def generate_tex_history(history):
    tex_content = r"""
\newpage
\section*{Revision History}
\addcontentsline{toc}{section}{Revision History}
\begingroup
\definecolor{mediumgray}{gray}{0.6}
\definecolor{darkgray}{gray}{0.3}
\definecolor{diffgreen}{rgb}{0, 0.5, 0}
\definecolor{diffred}{rgb}{0.7, 0, 0}

\newcommand{\commititem}[7]{%
    \noindent\begin{minipage}{\textwidth}
        \vspace{1mm}
        {\scriptsize\color{mediumgray} #1 \hspace{1mm} #2 \hspace{2mm} \texttt{#7}} \hfill 
        {\scriptsize \color{mediumgray} Total: #4 \hspace{1mm} 
        \color{diffgreen!80!black} +#5 \hspace{1mm} 
        \color{diffred!80!black} -#6} \\
        \vspace{0.5mm}
        {\small #3} \\
        \vspace{1.5mm}
        \hrule height 0.1pt
    \end{minipage}%
    \par\vspace{1mm}
}

"""
    for entry in history:
        # Escape LaTeX special characters in message
        message = entry['message'].replace('&', '\\&').replace('%', '\\%').replace('$', '\\$').replace('#', '\\#').replace('_', '\\_').replace('{', '\\{').replace('}', '\\}')
        tex_content += f"\\commititem{{{entry['date']}}}{{{entry['time']}}}{{{message}}}{{{entry['word_count']}}}{{{entry['added']}}}{{{entry['removed']}}}{{{entry['hash']}}}\n"
    
    tex_content += r"\endgroup"
    
    with open('git-history.tex', 'w') as f:
        f.write(tex_content)

def get_created_date(file_path):
    import re
    from datetime import datetime
    with open(file_path, 'r') as f:
        content = f.read()
        # Look for created: YYYY-MM-DD
        match = re.search(r'^created:\s*(.*)$', content, re.MULTILINE)
        if match:
            date_str = match.group(1).strip().strip('"').strip("'")
            try:
                # Try to parse and reformat for better look
                dt = datetime.strptime(date_str, '%Y-%m-%d')
                return dt.strftime('%d %b %Y')
            except:
                return date_str
    return "Unknown"

def main():
    target_file = 'repaper-first-draft.md'
    template_file = 'template_repaper-draft1.tex'
    
    if not os.path.exists(target_file):
        print(f"Error: {target_file} not found.")
        return

    print("Gathering git history...")
    history = get_git_history(target_file)
    
    if not history:
        print("No git history found for this file.")
        # We still want to run pandoc, but maybe without the history page?
        # Let's just create an empty tex file or one saying no history.
        with open('git-history.tex', 'w') as f:
            f.write("\\newpage\\section*{Commit History}\nNo history found.")
    else:
        generate_tex_history(history)
    
    if history:
        if history[0]['hash'] == 'Working Copy':
            if len(history) > 1:
                latest_commit_hash = history[1]['hash']
                latest_hash = f"{latest_commit_hash}-uncommited"
            else:
                latest_hash = "uncommited"
        else:
            latest_hash = history[0]['hash']
        
        # Use the already formatted date and time from history
        last_edited = f"{history[0]['date']} {history[0]['time']}"
    else:
        latest_hash = "no-git"
        last_edited = "Unknown"
        
    created_date = get_created_date(target_file)
    output_pdf = f"repaper-{latest_hash}.pdf"
    
    print(f"Generating {output_pdf}...")
    # Pass created and last_edited as variables to pandoc
    pandoc_cmd = (
        f'pandoc "{target_file}" -o "{output_pdf}" --template "{template_file}" '
        f'-V created_date="{created_date}" -V last_edited="{last_edited}"'
    )
    run_command(pandoc_cmd, capture_output=False)
    
    # Cleanup
    if os.path.exists('git-history.tex'):
        os.remove('git-history.tex')
    
    print("Done!")

if __name__ == "__main__":
    # Change directory to the script's directory so paths are relative to it
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    main()
