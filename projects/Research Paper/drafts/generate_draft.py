import subprocess
import os
import sys
import re
import argparse
import tempfile
import zipfile
import shutil

# Add scripts dir to path to load shared library
SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'scripts'))
sys.path.insert(0, SCRIPTS_DIR)
# DraftDown lives in scripts/public/ and is published separately.
sys.path.insert(0, os.path.join(SCRIPTS_DIR, 'public', 'draftdown'))
import draftdown

# Title-page defaults for this paper. A `supervisor:` / `place_year:` field in
# the draft's frontmatter, or the --supervisor / --place-year flags, override.
DEFAULT_SUPERVISOR = 'Prof. Ernst Wolff'
DEFAULT_PLACE_YEAR = 'Leuven, 2026'
ABSTRACT_FILE = 'abstract.md'
ABSTRACT_FILTER = 'templates/abstract-page.lua'
MARKDOWN_TEMPLATE = 'templates/template_repaper.md'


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

def get_frontmatter_field(file_path, field, default=''):
    """Read a scalar field from the YAML frontmatter block, or return default.

    Scoped to the leading --- block so a `supervisor:` line inside a draftnote
    in the body cannot be picked up by mistake.
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    match = re.match(r'^---\n(.*?)\n---', content, re.DOTALL)
    if not match:
        return default
    field_match = re.search(
        rf'^{re.escape(field)}:\s*(.*)$', match.group(1), re.MULTILINE
    )
    if not field_match:
        return default
    value = field_match.group(1).strip().strip('"').strip("'")
    return value if value else default


def count_words(content):
    """Return the shared DraftDown primary count for build metadata."""
    return draftdown.count_words(content)[0]


# Emphasis pairs: *word*, _word_, **word**, __word__. Bounded by non-word
# characters so that snake_case and a*b survive.
RE_EMPHASIS = re.compile(r'(?<!\w)([*_]{1,2})(\S.*?\S|\S)\1(?!\w)')


def count_characters(content):
    """Characters with spaces, on the text as a reader sees it.

    Emphasis markers are dropped because they are markup rather than text, and
    runs of whitespace collapse to one space, so rewrapping the source paragraph
    cannot move the number. Written for abstract.md, which is plain prose; it
    makes no attempt to strip draftnotes or footnotes the way count_words does.
    """
    text = draftdown.strip_frontmatter(content)
    text = RE_EMPHASIS.sub(r'\2', text)
    return len(' '.join(text.split()))


def preprocess_markdown(source_path, remove_blocknotes, remove_inlinenotes, accept_changes):
    """Read source, apply requested filters, return path to use for pandoc.

    Returns (path_to_use, temp_file_or_None).
    """
    with open(source_path, 'r', encoding='utf-8') as f:
        content = f.read()

    if remove_blocknotes:
        content = draftdown.RE_DIV_DRAFTNOTE.sub('', content)
        content = draftdown.RE_FENCED_DRAFTNOTE.sub('', content)
        
    if remove_inlinenotes:
        content = draftdown.strip_inline_footnotes(content)
        content = draftdown.RE_INLINE_DRAFTNOTE.sub('', content)
        
    if accept_changes:
        content = draftdown.transform_criticmarkup(content, mode='strip')
    else:
        # Normal rendering prepares everything into native Pandoc spans/divs
        content = draftdown.prepare_for_pandoc(content)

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


def get_abstract_pandoc_args(
    no_abstract, abstract_file=ABSTRACT_FILE, no_wordcount=False
):
    """Return shared Pandoc arguments for the standalone abstract."""
    if no_abstract:
        return ''
    try:
        with open(abstract_file, 'r', encoding='utf-8') as f:
            abstract_source = f.read()
    except OSError as exc:
        raise OSError(
            f'Cannot read {abstract_file}; restore it or use --no-abstract.'
        ) from exc

    word_count_arg = ''
    if not no_wordcount:
        abstract_words = count_words(abstract_source)
        abstract_chars = count_characters(abstract_source)
        word_count_arg = (
            f'-M abstract-word-count="{abstract_words:,}" '
            f'-M abstract-char-count="{abstract_chars:,}" '
        )

    return (
        f'-M abstract-file="{abstract_file}" '
        f'{word_count_arg}'
        f'--lua-filter="{ABSTRACT_FILTER}" '
    )


def main():
    parser = argparse.ArgumentParser(
        description='Generate a PDF or DOCX draft from working-draft-repaper.md with git revision history.'
    )
    parser.add_argument(
        '--no-blocknotes', action='store_true',
        help='Remove ```draftnote blocks from the output'
    )
    parser.add_argument(
        '--no-inlinenotes', action='store_true',
        help='Remove ^[...] and `? ...` inline footnotes from the output'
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
        help='Clean output: activates --no-blocknotes, --no-inlinenotes, --no-history, --accept-changes'
    )
    parser.add_argument(
        '--no-abstract', action='store_true',
        help='Omit abstract.md from PDF, DOCX, and Markdown output'
    )
    parser.add_argument(
        '--titlepage', action='store_true',
        help='Use the official KU Leuven / Institute of Philosophy title page (PDF only)'
    )
    parser.add_argument(
        '--final', action='store_true',
        help='Submission-ready build: --clean plus --titlepage, and no draft timestamps '
             'in the running header. Output is suffixed -final.'
    )
    parser.add_argument(
        '--supervisor',
        help='Supervisor name for the title page (default: the `supervisor` frontmatter field)'
    )
    parser.add_argument(
        '--place-year',
        help='Place and year line on the title page (default: Leuven, <current year>)'
    )
    parser.add_argument(
        '--no-wordcount', action='store_true',
        help='Omit the paper and abstract word-count statements'
    )
    parser.add_argument(
        '--no-lint', action='store_true',
        help='Skip the pre-build syntax check (lint_draft.py)'
    )
    args = parser.parse_args()

    if args.final:
        args.clean = True
        args.titlepage = True

    if args.clean:
        args.no_blocknotes = True
        args.no_inlinenotes = True
        args.no_history = True
        args.accept_changes = True

    if args.titlepage and args.format != 'pdf':
        print(
            f"WARNING: --titlepage/--final only affects PDF output; "
            f"the {args.format} build ignores it."
        )

    target_file = 'working-draft-repaper.md'
    template_file = 'templates/template_repaper-draft1.tex'
    reference_doc = 'templates/reference_repaper.docx'
    csl_file = 'templates/chicago-author-date.csl'

    if not os.path.exists(target_file):
        print(f"Error: {target_file} not found.")
        return

    try:
        abstract_pandoc_args = get_abstract_pandoc_args(
            args.no_abstract, no_wordcount=args.no_wordcount
        )
    except OSError as exc:
        print(f'Error: {exc}')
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

    history = None
    if not args.no_history:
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
        # Fast path if history is disabled or failed
        try:
            head_hash = subprocess.run(['git', 'log', '-1', '--format=%h', target_file], capture_output=True, text=True, check=True).stdout.strip()
            diff_check = subprocess.run(['git', 'status', '--porcelain', target_file], capture_output=True, text=True, check=True).stdout.strip()
            if diff_check:
                latest_hash = f"{head_hash}-uncommited" if head_hash else "uncommited"
            else:
                latest_hash = head_hash if head_hash else "no-git"
        except subprocess.CalledProcessError:
            latest_hash = "no-git"
        last_edited = "Unknown"

    # Build filename suffix based on Semantic Profile
    if args.final:
        suffix = '-final'
    elif args.no_abstract:
        suffix = '-custom'
    elif args.clean:
        suffix = '-clean'
    elif args.no_blocknotes or args.no_inlinenotes or args.no_history or args.accept_changes:
        suffix = '-custom'
    else:
        suffix = '-annotated'

    created_date = get_created_date(target_file)

    # Preprocess markdown (always runs — handles CriticMarkup at minimum)
    pandoc_input, tmp_file = preprocess_markdown(
        target_file, args.no_blocknotes, args.no_inlinenotes, args.accept_changes
    )

    # Word-count statement at the end of the text (required for submission).
    # Counted on the same basis as wordcount_toc.py — body prose plus proper
    # footnotes, with draftnotes, inline notes and the bibliography excluded —
    # and computed before the statement itself is appended, so it never counts
    # itself. Lands after the last section and before the bibliography.
    if not args.no_wordcount:
        with open(target_file, 'r', encoding='utf-8') as f:
            draft_words = count_words(f.read())
        # In the PDF the statement drops to the foot of the last text page, as
        # the abstract's does, but capped: \wordcountgap (defined in the LaTeX
        # template) stops it \wcgapmax below the last line rather than stranding
        # it at the bottom of a page the text barely reached. The \newpage before
        # the bibliography gives the glue something to stretch against. Markdown
        # and DOCX have no such page to sit at the bottom of, so they keep the
        # statement inline.
        vfill = '```{=latex}\n\\wordcountgap\n```\n' if args.format == 'pdf' else ''
        with open(pandoc_input, 'a', encoding='utf-8') as f:
            f.write(
                f'\n\n{vfill}'
                f'**Word count:** {draft_words:,} words '
                f'(body text and footnotes).\n'
            )
        print(f"Word count: {draft_words:,}")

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
            f'-s --template="{MARKDOWN_TEMPLATE}" '
            f'{abstract_pandoc_args}'
            f'--lua-filter="templates/div-to-env.lua" '
            f'--citeproc --bibliography="repaper-bibliography.bib" '
            f'--csl="{csl_file}" '
            f'--wrap=none '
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
            f'{abstract_pandoc_args}'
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

        # Title page variables. The template only reads these when `titlepage`
        # is set; title/subtitle/author come from the draft's own frontmatter.
        titlepage_vars = ''
        if args.titlepage:
            supervisor = args.supervisor or get_frontmatter_field(
                target_file, 'supervisor', DEFAULT_SUPERVISOR
            )
            place_year = args.place_year or get_frontmatter_field(
                target_file, 'place_year', DEFAULT_PLACE_YEAR
            )
            titlepage_vars = (
                f'-V titlepage=true -V supervisor="{supervisor}" '
                f'-V placeyear="{place_year}" '
            )
        if args.final:
            titlepage_vars += '-V final=true '

        # Stage 1: pandoc → .tex (with --biblatex so citations pass through to biber)
        tex_output = output_pdf.replace('.pdf', '.tex')
        pandoc_cmd = (
            f'pandoc "{pandoc_input}" -o "{tex_output}" --template "{template_file}" '
            f'--biblatex '
            f'{abstract_pandoc_args}'
            f'--lua-filter="templates/div-to-env.lua" '
            f'{titlepage_vars}'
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
