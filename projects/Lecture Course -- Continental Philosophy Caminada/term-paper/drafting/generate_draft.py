import subprocess
import os
import sys
import json
import re
import argparse
import tempfile
import zipfile
import shutil

# Add scripts dir to path to load shared library
SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'scripts'))
sys.path.insert(0, SCRIPTS_DIR)
# DraftDown lives in scripts/public/ and is published separately.
sys.path.insert(0, os.path.join(SCRIPTS_DIR, 'public', 'draftdown'))
import draftdown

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
    # Commits to ignore in the revision history (bogus/noise commits, by short hash)
    IGNORE_COMMITS = []

    # Find path relative to git root
    git_root = run_command("git rev-parse --show-toplevel")
    current_abs_path = os.path.abspath(file_path)
    rel_path_to_git_root = os.path.relpath(current_abs_path, git_root).replace('\\', '/')

    history = []

    # 1. Get history from git log
    log_cmd = f'git log --follow --name-only --format="COMMIT|%h|%p|%ai|%s" -- "{file_path}"'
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

def count_words(content):
    """Count words on the accepted-changes view: keepnotes and CriticMarkup markers stripped."""
    # We strip draftnotes, keepnotes, etc using the shared draftdown utility.
    bd = draftdown.compute_breakdown(content)
    return bd['body'] + bd['proper_footnotes']


# The bibliography lives inside draft.md -- citeproc fills the `#refs` div the
# file ends with -- so the closing word-count statement has to be spliced in
# ahead of that tail rather than appended to the file. Matches the optional
# raw-LaTeX page break that precedes the heading, so the statement lands before
# the break and stays on the last page of the text.
RE_BIBLIOGRAPHY_TAIL = re.compile(
    r'^(?:`\\newpage`\{=latex\}[ \t]*\n+)?#{1,6}[ \t]+Bibliography\b',
    re.MULTILINE
)
RE_REFS_DIV = re.compile(r'^:::+[ \t]*\{#refs[^}]*\}', re.MULTILINE)


def insert_word_count(content, statement):
    """Place the word-count statement after the last section, before the bibliography."""
    match = RE_BIBLIOGRAPHY_TAIL.search(content) or RE_REFS_DIV.search(content)
    if not match:
        return content.rstrip('\n') + '\n\n' + statement + '\n'
    head = content[:match.start()].rstrip('\n')
    return f'{head}\n\n{statement}\n\n{content[match.start():]}'


def get_frontmatter_field(file_path, field, default=''):
    """Read a scalar field from the YAML frontmatter block, or return default.

    Scoped to the leading --- block so a `course:` line inside a draftnote in
    the body cannot be picked up by mistake.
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


BIB_ONLY_FILTER = 'templates/bib-only.lua'


def count_bibliography_words(source_path, csl_json_file, csl_file):
    """Count the words citeproc will print in the reference list.

    This assignment counts the bibliography inside the word limit, so the
    closing statement has to include it. The list does not exist in draft.md --
    citeproc builds it from the citations -- so it is rendered here to plain
    text with everything but the `#refs` div discarded, and its words counted
    the way a word processor would, on whitespace.

    The filter is passed after --citeproc so the div is already filled.
    Returns 0 if the render fails, so a build never dies over a word count.
    """
    result = subprocess.run(
        ['pandoc', source_path, '-t', 'plain', '--wrap=none',
         '--citeproc', '--bibliography=' + csl_json_file, '--csl=' + csl_file,
         '--lua-filter=' + BIB_ONLY_FILTER],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"WARNING: could not render the bibliography for counting:\n{result.stderr}")
        return 0
    return len(result.stdout.split())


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

# CSL fields dropped from the rendered reference list (see build_csl_json).
# The bibliography counts inside this paper's word limit, so fields that cost
# words without identifying the work are candidates for suppression:
# 'collection-title' (the series) and 'original-title' ("Originally published
# as ..."). Measured against the current bibliography, dropping both saves 16
# words -- all of it series, since no entry carries an origtitle -- so nothing
# is suppressed by default and the reference list stays complete. Add the field
# names here to trim; they stay in references.bib, which remains the record.
SUPPRESSED_CSL_FIELDS = ()


def build_csl_json(bib_path, out_path):
    """Convert references.bib to CSL JSON, promoting canonical texts.

    references.bib stays the single source of truth; this is a build artifact.
    The conversion exists because CSL's `classic` item type -- which cites a
    work by shorthand and canonical locator ("FO, SW III [229-30]") instead of
    author-date, per CMOS18 14.143-14.147 -- has no BibTeX entry type pandoc
    recognises. Flag such entries in the .bib with `keywords = {classic}` and
    give them a `shorttitle`; both survive the conversion (as `keyword` and
    `title-short`), and the type is rewritten here.
    """
    result = subprocess.run(
        ['pandoc', bib_path, '-t', 'csljson'],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"Error converting {bib_path} to CSL JSON:\n{result.stderr}")
        sys.exit(1)

    entries = json.loads(result.stdout)
    for entry in entries:
        for field in SUPPRESSED_CSL_FIELDS:
            entry.pop(field, None)

        # `origtitle` names a work in its own language -- German here -- but the
        # item itself is English, so citeproc applies English title-case to it.
        # Brace-protecting the field in the .bib does not survive this
        # conversion (pandoc's csljson writer drops the protection), so the
        # nocase span is added here instead, on the JSON that citeproc reads.
        orig_title = entry.get('original-title')
        if orig_title and '<span' not in orig_title:
            entry['original-title'] = (
                f'<span class="nocase">{orig_title}</span>'
            )

        keywords = [k.strip() for k in entry.pop('keyword', '').split(',')]
        if 'classic' not in keywords:
            continue
        entry['type'] = 'classic'

        # A canonical text may exist in two authoritative editions rather than
        # over a span of years -- the Ideas' 1797 and 1803. Written
        # `origdate = {1797/1803}`, that arrives as a two-part CSL date and
        # would render as the range "(1797-1803)", which reads as composition
        # time. Emit it as a literal so both editions show as printed.
        parts = entry.get('original-date', {}).get('date-parts', [])
        if len(parts) > 1:
            entry['original-date'] = {'literal': '/'.join(str(p[0]) for p in parts)}

    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(entries, f, indent=1)

    return out_path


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
        description='Generate a PDF or DOCX draft from draft.md with git revision history.'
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
        '--final', action='store_true',
        help='Submission-ready build: --clean, and no draft timestamps in the '
             'running header. Output is suffixed -final.'
    )
    parser.add_argument(
        '--no-wordcount', action='store_true',
        help='Omit the closing word-count statement'
    )
    parser.add_argument(
        '--no-lint', action='store_true',
        help='Skip the pre-build syntax check (lint_draft.py)'
    )
    args = parser.parse_args()

    if args.final:
        args.clean = True

    if args.clean:
        args.no_blocknotes = True
        args.no_inlinenotes = True
        args.no_history = True
        args.accept_changes = True

    if args.final and args.format != 'pdf':
        print(
            f"WARNING: --final only drops the header timestamps in PDF output; "
            f"the {args.format} build otherwise matches --clean."
        )

    target_file = 'draft.md'
    template_file = 'templates/template_resem-draft1.tex'
    reference_doc = 'templates/reference_resem.docx'
    csl_file = 'templates/chicago-author-date.csl'
    bibliography_file = 'references.bib'
    # citeproc reads the generated CSL JSON, not the .bib -- see build_csl_json()
    csl_json_file = 'references.json'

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
    elif args.clean:
        suffix = '-clean'
    elif args.no_blocknotes or args.no_inlinenotes or args.no_history or args.accept_changes:
        suffix = '-custom'
    else:
        suffix = '-annotated'

    created_date = get_created_date(target_file)

    # Regenerate the CSL JSON every build so it cannot drift from references.bib
    build_csl_json(bibliography_file, csl_json_file)

    # Preprocess markdown (always runs — handles CriticMarkup at minimum)
    pandoc_input, tmp_file = preprocess_markdown(
        target_file, args.no_blocknotes, args.no_inlinenotes, args.accept_changes
    )

    # Word-count statement at the end of the text. Counted on the same basis as
    # wordcount_toc.py — body prose plus proper footnotes, with draftnotes and
    # inline notes excluded — from draft.md rather than the preprocessed copy,
    # so the number does not move with the build flags, and never counts itself.
    if not args.no_wordcount:
        with open(target_file, 'r', encoding='utf-8') as f:
            draft_words = count_words(f.read())
        # The bibliography counts against the limit, so it is rendered and
        # counted too. Counted from the preprocessed copy, whose citations are
        # what citeproc will actually resolve.
        bib_words = count_bibliography_words(
            pandoc_input, csl_json_file, csl_file
        )
        total_words = draft_words + bib_words
        # In the PDF the statement drops to the foot of the last text page, but
        # capped: \wordcountgap (defined in the LaTeX template) stops it
        # \wcgapmax below the last line rather than stranding it at the bottom
        # of a page the text barely reached. The page break before the
        # bibliography gives the glue something to stretch against. Markdown and
        # DOCX have no such page, so they keep the statement inline.
        vfill = '```{=latex}\n\\wordcountgap\n```\n\n' if args.format == 'pdf' else ''
        with open(pandoc_input, 'r', encoding='utf-8') as f:
            content = f.read()
        statement = (
            f'{vfill}**Word count:** {total_words:,} words '
            f'({draft_words:,} body text and footnotes, '
            f'{bib_words:,} bibliography).'
        )
        with open(pandoc_input, 'w', encoding='utf-8') as f:
            f.write(insert_word_count(content, statement))
        print(
            f"Word count: {total_words:,} "
            f"({draft_words:,} text + {bib_words:,} bibliography)"
        )

    if args.format == 'md':
        output_md = f"caminada-{latest_hash}{suffix}.md"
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
            f'--citeproc --bibliography="{csl_json_file}" '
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
        output_docx = f"caminada-{latest_hash}{suffix}.docx"
        print(f"Generating {output_docx}...")
        if not args.accept_changes:
            with open(target_file, 'r', encoding='utf-8') as _f:
                if re.search(r'\{(\+\+|--|~~|==|>>)', _f.read()):
                    print(
                        "WARNING: CriticMarkup markers detected. The DOCX will tag them "
                        "with custom-styles (CriticInsertion/CriticDeletion/CriticHighlight/"
                        "CriticComment), but reference_resem.docx does not yet define "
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
            f'--citeproc --bibliography="{csl_json_file}" '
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
        output_pdf = f"caminada-{latest_hash}{suffix}.pdf"

        if args.no_history:
            # Write empty file so \IfFileExists in template finds nothing meaningful
            with open('git-history.tex', 'w') as f:
                f.write('')
        elif not history:
            with open('git-history.tex', 'w') as f:
                f.write("\\newpage\\section*{Commit History}\nNo history found.")
        else:
            generate_tex_history(history)

        print(f"Generating {output_pdf}...")

        # Stage 1: pandoc → .tex, with citations and the bibliography already
        # rendered by citeproc (no biblatex, so no biber stage to lose)
        tex_output = output_pdf.replace('.pdf', '.tex')
        # The template only drops the running header's draft timestamps when
        # `final` is set; the dates are still passed so the else-branch has them.
        final_var = '-V final=true ' if args.final else ''
        pandoc_cmd = (
            f'pandoc "{pandoc_input}" -o "{tex_output}" --template "{template_file}" '
            f'--citeproc --bibliography="{csl_json_file}" '
            f'--csl="{csl_file}" '
            f'--lua-filter="templates/div-to-env.lua" '
            f'{final_var}'
            f'-V created_date="{created_date}" -V last_edited="{last_edited}"'
        )
        run_command(pandoc_cmd, capture_output=False)

        # Stage 2: latexmk → PDF
        latexmk_cmd = f'latexmk -pdf -interaction=nonstopmode "{tex_output}"'
        run_command(latexmk_cmd, capture_output=False)

        # Cleanup
        if tmp_file and os.path.exists(tmp_file):
            os.remove(tmp_file)
        if os.path.exists('git-history.tex'):
            os.remove('git-history.tex')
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
