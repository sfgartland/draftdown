import subprocess
import os
import re
import argparse
import tempfile
import zipfile
import shutil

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
    # Commits to ignore in the revision history
    IGNORE_COMMITS = ['34c016c']

    # Find path relative to git root
    git_root = run_command("git rev-parse --show-toplevel")
    current_abs_path = os.path.abspath(file_path)
    rel_path_to_git_root = os.path.relpath(current_abs_path, git_root).replace('\\', '/')

    history = []

    # 1. Get history from git log
    log_cmd = f'git log --follow --name-only --format="COMMIT|%h|%p|%ai|%s" -- "{file_path}"'
    log_output = run_command(log_cmd)
    
    # Fallback for uncommitted rename to preserve history before commit
    if not log_output and file_path == 'working-draft-repaper.md':
        log_cmd = f'git log --follow --name-only --format="COMMIT|%h|%p|%ai|%s" -- repaper-first-draft.md'
        log_output = run_command(log_cmd)

    commits = []
    if log_output:
        current_commit = None
        for line in log_output.split('\n'):
            line = line.strip()
            if not line: continue
            
            if line.startswith('COMMIT|'):
                if current_commit:
                    commits.append(current_commit)
                parts = line[7:].split('|', 3)
                commit_hash = parts[0]
                parents = parts[1].split(' ')
                parent_hash = parents[0] if (len(parents) > 0 and parents[0]) else None
                full_date = parts[2]
                message = parts[3]
                
                # Format date and time
                raw_date = full_date.split(' ')[0]
                try:
                    from datetime import datetime
                    dt = datetime.strptime(raw_date, '%Y-%m-%d')
                    date_part = dt.strftime('%d %b %Y')
                except:
                    date_part = raw_date
                time_part = full_date.split(' ')[1][:5] # HH:MM
                
                current_commit = {
                    'hash': commit_hash,
                    'parent': parent_hash,
                    'date': date_part,
                    'time': time_part,
                    'message': message,
                    'path': None # Will be filled by next line
                }
            elif current_commit and current_commit['path'] is None:
                # The line following the COMMIT line is the path
                current_commit['path'] = line

        if current_commit:
            commits.append(current_commit)

        for commit in commits:
            commit_hash = commit['hash']
            if commit_hash in IGNORE_COMMITS:
                continue

            parent_hash = commit['parent']
            commit_path = commit['path'] if commit['path'] else rel_path_to_git_root
            commit_path = commit_path.replace('\\', '/')
            
            # Get total word count at that commit
            content = run_command(f'git show {commit_hash}:"{commit_path}"')
            word_count = count_words(content) if content is not None else 0
            
            # Calculate diff stats
            added = 0
            removed = 0
            if parent_hash:
                # Need :/ to ensure path is relative to root
                cmd = f'git diff --word-diff=porcelain {parent_hash} {commit_hash} -- ":/{commit_path}"'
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
                'date': commit['date'],
                'time': commit['time'],
                'message': commit['message'],
                'word_count': word_count,
                'added': added,
                'removed': removed
            })

    # 2. Check for uncommitted changes
    head_path = commits[0]['path'] if commits and commits[0]['path'] else rel_path_to_git_root
    head_path = head_path.replace('\\', '/')
    
    # We diff between HEAD path and current working tree path
    diff_check = run_command(f'git diff HEAD -- ":/{head_path}" ":/{rel_path_to_git_root}"')
    if diff_check:
        # Get current word count
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                word_count = count_words(content)
        except FileNotFoundError:
            word_count = 0
        
        # Calculate diff stats from HEAD
        added = 0
        removed = 0
        cmd = f'git diff -M --word-diff=porcelain HEAD -- ":/{head_path}" ":/{rel_path_to_git_root}"'
        diff_output = run_command(cmd)
        if diff_output:
            for d_line in diff_output.split('\n'):
                if d_line.startswith('+') and not d_line.startswith('+++'):
                    added += len(d_line[1:].split())
                elif d_line.startswith('-') and not d_line.startswith('---'):
                    removed += len(d_line[1:].split())
        
        from datetime import datetime
        now = datetime.now()
        history.insert(0, {
            'hash': 'Working Copy',
            'date': now.strftime('%d %b %Y'),
            'time': now.strftime('%H:%M'),
            'message': '[UNCOMMITTED CHANGES]',
            'word_count': word_count,
            'added': added,
            'removed': removed
        })

    return history

_TEX_ESCAPE = {
    '\\': r'\textbackslash{}',
    '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
    '_': r'\_', '{': r'\{', '}': r'\}',
    '~': r'\textasciitilde{}', '^': r'\textasciicircum{}',
}
_TEX_ESCAPE_RE = re.compile(
    '|'.join(re.escape(k) for k in sorted(_TEX_ESCAPE, key=len, reverse=True))
)


def tex_escape(s):
    """Escape LaTeX specials in a plain string (single pass, no double-escaping).

    Covers ^ ~ \\ in addition to & % $ # _ { } — a commit message containing,
    e.g., `^[]` would otherwise trigger 'Missing $ inserted' in the history table.
    """
    return _TEX_ESCAPE_RE.sub(lambda m: _TEX_ESCAPE[m.group()], s)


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
        message = tex_escape(entry['message'])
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

def strip_draftnotes(content):
    """Remove ```draftnote ... ``` fenced blocks from markdown content."""
    return re.sub(r'^```draftnote[ \t]*\r?\n.*?\n```[ \t]*$', '', content,
                  flags=re.DOTALL | re.MULTILINE)

def strip_keepnotes(content):
    """Remove ```keepnote ... ``` fenced blocks from markdown content."""
    return re.sub(r'^```keepnote[ \t]*\r?\n.*?\n```[ \t]*$', '', content,
                  flags=re.DOTALL | re.MULTILINE)

def count_words(content):
    """Count words on the accepted-changes view: keepnotes and CriticMarkup markers stripped."""
    return len(transform_criticmarkup(strip_keepnotes(content), mode='strip').split())


def transform_criticmarkup(content, mode='render'):
    """Convert CriticMarkup markers in a markdown string.

    mode='render': produce pandoc bracketed-spans (handled by div-to-env.lua).
    mode='strip':  accept all changes — deletions removed, insertions/substitutions kept,
                   highlights kept (plain), comments removed.

    Supported markers:
      {++ ins ++}, {-- del --}, {~~ old ~> new ~~}, {== hl ==}, {>> comment <<}

    Substitutions are decomposed into a deletion span followed by an insertion span so
    that the lua filter can style them independently.
    """
    if mode == 'strip':
        content = re.sub(r'\{~~(.*?)~>(.*?)~~\}', r'\2', content, flags=re.DOTALL)
        content = re.sub(r'\{\+\+(.*?)\+\+\}', r'\1', content, flags=re.DOTALL)
        content = re.sub(r'\{--(.*?)--\}', '', content, flags=re.DOTALL)
        content = re.sub(r'\{==(.*?)==\}', r'\1', content, flags=re.DOTALL)
        content = re.sub(r'\{>>(.*?)<<\}', '', content, flags=re.DOTALL)
        return content

    # render mode — substitution first so its inner ~> doesn't get partially matched
    content = re.sub(
        r'\{~~(.*?)~>(.*?)~~\}',
        lambda m: f'[{m.group(1)}]{{.criticDel}}[{m.group(2)}]{{.criticIns}}',
        content, flags=re.DOTALL,
    )
    content = re.sub(r'\{\+\+(.*?)\+\+\}', r'[\1]{.criticIns}', content, flags=re.DOTALL)
    content = re.sub(r'\{--(.*?)--\}', r'[\1]{.criticDel}', content, flags=re.DOTALL)
    content = re.sub(r'\{==(.*?)==\}', r'[\1]{.criticHighlight}', content, flags=re.DOTALL)
    content = re.sub(r'\{>>(.*?)<<\}', r'[\1]{.criticComment}', content, flags=re.DOTALL)
    return content

def strip_inline_footnotes(content):
    """Remove ^[...] inline footnotes from markdown content, handling nested brackets."""
    result = []
    i = 0
    while i < len(content):
        if content[i:i+2] == '^[':
            # Walk forward matching brackets
            depth = 0
            j = i + 1
            matched = False
            while j < len(content):
                if content[j] == '[':
                    depth += 1
                elif content[j] == ']':
                    depth -= 1
                    if depth == 0:
                        j += 1
                        matched = True
                        break
                elif content[j:j+2] == '\n\n':
                    # Inline footnotes in pandoc cannot contain multiple paragraphs.
                    # If we see \n\n, this is likely an unclosed bracket eating the document.
                    break
                j += 1
            
            if matched:
                i = j
            else:
                result.append(content[i])
                i += 1
        else:
            result.append(content[i])
            i += 1
    return ''.join(result)

def strip_inline_draftnotes(content):
    """Remove inline draftnotes (`draftnote ...` or `? ...`) from markdown content."""
    content = re.sub(r'`draftnote\s+[^`]*`', '', content)
    content = re.sub(r'`\?\s+[^`]*`', '', content)
    return content

def preprocess_markdown(source_path, remove_draftnotes, remove_footnotes, accept_changes):
    """Read source, apply requested filters, return path to use for pandoc.

    Returns (path_to_use, temp_file_or_None).

    CriticMarkup is always transformed: stripped if accept_changes is True, otherwise
    rewritten to pandoc bracketed-spans (handled downstream by div-to-env.lua).
    """
    with open(source_path, 'r', encoding='utf-8') as f:
        content = f.read()

    if remove_draftnotes:
        content = strip_draftnotes(content)
        content = strip_inline_draftnotes(content)
    if remove_footnotes:
        content = strip_inline_footnotes(content)
    content = transform_criticmarkup(
        content, mode='strip' if accept_changes else 'render'
    )

    tmp = tempfile.NamedTemporaryFile(
        mode='w', suffix='.md', dir='.', delete=False, encoding='utf-8'
    )
    tmp.write(content)
    tmp.close()
    return tmp.name, tmp.name

def fix_docx_toc(docx_path):
    """Patch a docx so Word auto-updates fields (TOC) on open."""
    tmp_dir = docx_path + '_tmp'
    with zipfile.ZipFile(docx_path, 'r') as z:
        z.extractall(tmp_dir)

    settings_path = os.path.join(tmp_dir, 'word', 'settings.xml')
    with open(settings_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Add updateFields setting if not already present
    if 'updateFields' not in content:
        content = content.replace(
            '</w:settings>',
            '  <w:updateFields w:val="true"/>\n</w:settings>'
        )
        with open(settings_path, 'w', encoding='utf-8') as f:
            f.write(content)

    # Repack the docx
    with zipfile.ZipFile(docx_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(tmp_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, tmp_dir)
                z.write(file_path, arcname)

    shutil.rmtree(tmp_dir)


def generate_docx_history(history):
    """Generate a markdown string with revision history table for docx output."""
    lines = [
        '',
        '# Revision History {.unnumbered}',
        '',
        '| Date | Time | Message | Words | +/- | Hash |',
        '|------|------|---------|------:|-----|------|',
    ]
    for entry in history:
        msg = entry['message']
        lines.append(
            f"| {entry['date']} | {entry['time']} | {msg} "
            f"| {entry['word_count']} | +{entry['added']} -{entry['removed']} "
            f"| `{entry['hash']}` |"
        )
    lines.append('')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='Generate a PDF or DOCX draft from working-draft-repaper.md with git revision history.'
    )
    parser.add_argument(
        '--no-draftnotes', action='store_true',
        help='Remove ```draftnote blocks from the output'
    )
    parser.add_argument(
        '--no-inlinenotes', action='store_true',
        help='Remove ^[...] inline footnotes from the output'
    )
    parser.add_argument(
        '--format', choices=['pdf', 'docx', 'md'], default='pdf',
        help='Output format (default: pdf)'
    )
    parser.add_argument(
        '--no-history', action='store_true',
        help='Omit the revision history from the output'
    )
    parser.add_argument(
        '--accept-changes', action='store_true',
        help='Strip CriticMarkup, accepting all edits (deletions removed, insertions kept, comments removed)'
    )
    parser.add_argument(
        '--clean', action='store_true',
        help='Clean output: activates --no-draftnotes, --no-inlinenotes, --no-history, --accept-changes'
    )
    parser.add_argument(
        '--no-lint', action='store_true',
        help='Skip the pre-build syntax check (lint_draft.py)'
    )
    args = parser.parse_args()

    if args.clean:
        args.no_draftnotes = True
        args.no_inlinenotes = True
        args.no_history = True
        args.accept_changes = True

    target_file = 'working-draft-repaper.md'
    template_file = 'templates/template_repaper-draft1.tex'
    reference_doc = 'templates/reference_repaper.docx'
    csl_file = 'templates/chicago-author-date.csl'

    if not os.path.exists(target_file):
        print(f"Error: {target_file} not found.")
        return

    # Pre-build syntax check. Errors block the build (they otherwise produce a
    # broken PDF — e.g. a dropped bibliography); warnings are advisory.
    if not args.no_lint:
        import lint_draft
        diags = lint_draft.lint_file(target_file)
        lint_draft.report(diags, target_file)
        errors = [d for d in diags if d.severity == lint_draft.Severity.ERROR]
        if errors:
            print(
                f"\nAborting: {len(errors)} syntax error(s) in {target_file}. "
                f"Fix them, or rerun with --no-lint to build anyway."
            )
            return

    print("Gathering git history...")
    history = get_git_history(target_file)

    if history:
        if history[0]['hash'] == 'Working Copy':
            if len(history) > 1:
                latest_commit_hash = history[1]['hash']
                latest_hash = f"{latest_commit_hash}-uncommited"
            else:
                latest_hash = "uncommited"
        else:
            latest_hash = history[0]['hash']

        last_edited = f"{history[0]['date']} {history[0]['time']}"
    else:
        latest_hash = "no-git"
        last_edited = "Unknown"

    # Build filename suffix from options
    suffix_parts = []
    if args.no_draftnotes:
        suffix_parts.append('no-draftnotes')
    if args.no_inlinenotes:
        suffix_parts.append('no-inlinenotes')
    if args.accept_changes:
        suffix_parts.append('accepted')
    suffix = '-' + '-'.join(suffix_parts) if suffix_parts else ''

    created_date = get_created_date(target_file)

    # Preprocess markdown (always runs — handles CriticMarkup at minimum)
    pandoc_input, tmp_file = preprocess_markdown(
        target_file, args.no_draftnotes, args.no_inlinenotes, args.accept_changes
    )

    if args.format == 'md':
        output_md = f"repaper-{latest_hash}{suffix}.md"
        print(f"Generating {output_md}...")

        # For md, append revision history to the markdown input BEFORE citeproc
        md_input = pandoc_input
        md_tmp = None
        if history and not args.no_history:
            history_md = generate_docx_history(history)
            with open(pandoc_input, 'r', encoding='utf-8') as f:
                content = f.read()
            md_tmp = tempfile.NamedTemporaryFile(
                mode='w', suffix='.md', dir='.', delete=False, encoding='utf-8'
            )
            md_tmp.write(content + '\n' + history_md)
            md_tmp.close()
            md_input = md_tmp.name

        pandoc_cmd = (
            f'pandoc "{md_input}" -o "{output_md}" '
            f'--lua-filter="templates/div-to-env.lua" '
            f'--citeproc --bibliography="repaper-bibliography.bib" '
            f'--csl="{csl_file}" '
            f'-t markdown'
        )

        run_command(pandoc_cmd)

        # Cleanup
        if tmp_file and os.path.exists(tmp_file):
            os.remove(tmp_file)
        if md_tmp and os.path.exists(md_tmp.name):
            os.remove(md_tmp.name)
    elif args.format == 'docx':
        output_docx = f"repaper-{latest_hash}{suffix}.docx"
        print(f"Generating {output_docx}...")
        if not args.accept_changes:
            with open(target_file, 'r', encoding='utf-8') as _f:
                if re.search(r'\{(\+\+|--|~~|==|>>)', _f.read()):
                    print(
                        "WARNING: CriticMarkup markers detected. The DOCX will tag them "
                        "with custom-styles (CriticInsertion/CriticDeletion/CriticHighlight/"
                        "CriticComment), but reference_repaper.docx does not yet define "
                        "these styles, so the edits will render as plain text in Word. "
                        "Use --accept-changes for a clean DOCX, or add the styles to the "
                        "reference doc."
                    )

        # For docx, append revision history to the markdown input
        docx_input = pandoc_input
        docx_tmp = None
        if history and not args.no_history:
            history_md = generate_docx_history(history)
            with open(pandoc_input, 'r', encoding='utf-8') as f:
                content = f.read()
            docx_tmp = tempfile.NamedTemporaryFile(
                mode='w', suffix='.md', dir='.', delete=False, encoding='utf-8'
            )
            docx_tmp.write(content + '\n' + history_md)
            docx_tmp.close()
            docx_input = docx_tmp.name

        pandoc_cmd = (
            f'pandoc "{docx_input}" -o "{output_docx}" '
            f'--lua-filter="templates/div-to-env.lua" '
            f'--citeproc --bibliography="repaper-bibliography.bib" '
            f'--csl="{csl_file}" '
            f'--toc '
        )
        if os.path.exists(reference_doc):
            pandoc_cmd += f'--reference-doc="{reference_doc}" '

        run_command(pandoc_cmd, capture_output=False)

        # Set Word to update fields (including TOC) on open
        fix_docx_toc(output_docx)

        # Cleanup
        if tmp_file and os.path.exists(tmp_file):
            os.remove(tmp_file)
        if docx_tmp and os.path.exists(docx_tmp.name):
            os.remove(docx_tmp.name)

    else:
        output_pdf = f"repaper-{latest_hash}{suffix}.pdf"

        if args.no_history:
            # Write empty file so \IfFileExists in template finds nothing meaningful
            with open('git-history.tex', 'w') as f:
                f.write('')
        elif not history:
            with open('git-history.tex', 'w') as f:
                f.write("\\newpage\\section*{Commit History}\nNo history found.")
        else:
            generate_tex_history(history)

        # Compile frontmatter.md to frontmatter.tex if it exists
        frontmatter_file = 'frontmatter.md'
        frontmatter_tex = 'frontmatter.tex'
        if os.path.exists(frontmatter_file):
            print("Compiling frontmatter.md...")
            run_command(f'pandoc "{frontmatter_file}" -o "{frontmatter_tex}"', capture_output=False)

        print(f"Generating {output_pdf}...")

        # Stage 1: pandoc → .tex (with --biblatex so citations pass through to biber)
        tex_output = output_pdf.replace('.pdf', '.tex')
        pandoc_cmd = (
            f'pandoc "{pandoc_input}" -o "{tex_output}" --template "{template_file}" '
            f'--biblatex '
            f'--lua-filter="templates/div-to-env.lua" '
            f'-V created_date="{created_date}" -V last_edited="{last_edited}"'
        )
        run_command(pandoc_cmd, capture_output=False)

        # Stage 2: latexmk → PDF (handles pdflatex + biber passes automatically)
        latexmk_cmd = f'latexmk -pdf -interaction=nonstopmode "{tex_output}"'
        run_command(latexmk_cmd, capture_output=False)

        # Cleanup
        if tmp_file and os.path.exists(tmp_file):
            os.remove(tmp_file)
        if os.path.exists('git-history.tex'):
            os.remove('git-history.tex')
        if os.path.exists(frontmatter_tex):
            os.remove(frontmatter_tex)
        # Clean latexmk auxiliary files
        for ext in ['.aux', '.bbl', '.bcf', '.blg', '.fdb_latexmk', '.fls', '.log', '.out', '.run.xml', '.toc']:
            aux_file = output_pdf.replace('.pdf', ext)
            if os.path.exists(aux_file):
                os.remove(aux_file)
        # Remove intermediate .tex
        if os.path.exists(tex_output):
            os.remove(tex_output)

    print("Done!")

if __name__ == "__main__":
    # Change directory to the script's directory so paths are relative to it
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    main()
