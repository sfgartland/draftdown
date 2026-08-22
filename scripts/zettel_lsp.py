#!/usr/bin/env python3
import os
import re
import sys
import json
from typing import List, Tuple, Optional, Dict
from pygls.lsp.server import LanguageServer
from lsprotocol.types import (
    SemanticTokensLegend,
    SemanticTokensParams,
    SemanticTokens,
    TEXT_DOCUMENT_SEMANTIC_TOKENS_FULL,
    TEXT_DOCUMENT_DID_OPEN,
    TEXT_DOCUMENT_DID_CHANGE,
    TEXT_DOCUMENT_DID_SAVE,
    TEXT_DOCUMENT_HOVER,
    TEXT_DOCUMENT_CODE_ACTION,
    Diagnostic,
    DiagnosticSeverity,
    Position,
    Range,
    Hover,
    MarkupContent,
    MarkupKind,
    CodeAction,
    CodeActionParams,
    CodeActionKind,
    WorkspaceEdit,
    TextEdit,
    TextDocumentEdit,
    OptionalVersionedTextDocumentIdentifier,
)

# Add relevant directories to sys.path for imports
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)
# DraftDown lives in scripts/public/ and is published separately.
sys.path.insert(0, os.path.join(SCRIPTS_DIR, 'public', 'draftdown'))

# Dynamically add the research paper drafts folder for lint_draft.
# TODO: drop this once the linter moves into public/draftdown (P3) -- the
# LSP should not depend on one paper's folder existing.
ZETTEL_ROOT = os.path.dirname(SCRIPTS_DIR)
RESEARCH_DRAFTS_DIR = os.path.join(ZETTEL_ROOT, "projects", "Research Paper", "drafts")
sys.path.insert(0, RESEARCH_DRAFTS_DIR)

try:
    import wordcount_toc
    import zk_utils
    import bib_utils
    import lint_draft
except ImportError as e:
    # We'll log this to stderr which Helix captures in its log
    print(f"LSP Import Error: {e}", file=sys.stderr)

server = LanguageServer("zettel-lsp", "v1.0")

import draftdown

# --- Configuration & State ---
BIB_LIBRARY = None
ZK_NOTES_CACHE = None
LAST_CACHE_TIME = 0
CACHE_TTL = 30 # seconds

def refresh_caches():
    global BIB_LIBRARY, ZK_NOTES_CACHE, LAST_CACHE_TIME
    import time
    now = time.time()
    if now - LAST_CACHE_TIME < CACHE_TTL:
        return
        
    try:
        BIB_LIBRARY = bib_utils.load_bib_library()
        ZK_NOTES_CACHE = zk_utils.get_zk_notes()
        LAST_CACHE_TIME = now
    except Exception as e:
        print(f"Cache refresh error: {e}", file=sys.stderr)

# --- Semantic Tokens ---
TOKEN_TYPES = [
    "criticAddition",
    "criticDeletion",
    "criticSubstitution",
    "criticHighlight",
    "criticComment",
    "draftnoteBlock",
    "keepnoteBlock",
    "draftnoteInline",
]
TOKEN_MODIFIERS = []

PATTERNS = [
    (draftdown.RE_CRITIC_ADD, "criticAddition"),
    (draftdown.RE_CRITIC_DEL, "criticDeletion"),
    (draftdown.RE_CRITIC_SUB, "criticSubstitution"),
    (draftdown.RE_CRITIC_HL, "criticHighlight"),
    (draftdown.RE_CRITIC_COM, "criticComment"),
    (draftdown.RE_FENCED_DRAFTNOTE, "draftnoteBlock"),
    (draftdown.RE_FENCED_KEEPNOTE, "keepnoteBlock"),
    (draftdown.RE_INLINE_DRAFTNOTE, "draftnoteInline"),
]

def encode_semantic_tokens(text: str) -> List[int]:
    matches = []
    for pattern, t_type in PATTERNS:
        for m in pattern.finditer(text):
            matches.append((m.start(), m.end(), t_type))
    matches.sort(key=lambda x: x[0])
    
    filtered_matches = []
    last_end = -1
    for start, end, t_type in matches:
        if start < last_end: continue
        filtered_matches.append((start, end, t_type))
        last_end = end
        
    lines = text.splitlines(keepends=True)
    if not lines: return []

    def offset_to_pos(offset: int) -> Tuple[int, int]:
        current = 0
        for i, line in enumerate(lines):
            if current + len(line) > offset:
                return i, offset - current
            current += len(line)
        return max(0, len(lines)-1), len(lines[-1]) if lines else 0

    abs_tokens = []
    for start, end, t_type in filtered_matches:
        start_line, start_char = offset_to_pos(start)
        end_line, end_char = offset_to_pos(end)
        type_idx = TOKEN_TYPES.index(t_type)
        
        if start_line == end_line:
            abs_tokens.append((start_line, start_char, end_char - start_char, type_idx, 0))
        else:
            first_len = len(lines[start_line].rstrip('\r\n')) - start_char
            if first_len > 0:
                abs_tokens.append((start_line, start_char, first_len, type_idx, 0))
            for l in range(start_line + 1, end_line):
                mid_len = len(lines[l].rstrip('\r\n'))
                if mid_len > 0:
                    abs_tokens.append((l, 0, mid_len, type_idx, 0))
            if end_char > 0:
                abs_tokens.append((end_line, 0, end_char, type_idx, 0))
                
    abs_tokens.sort(key=lambda x: (x[0], x[1]))
    rel_tokens = []
    prev_line, prev_char = 0, 0
    for l, c, length, t, m in abs_tokens:
        delta_line = l - prev_line
        delta_char = c if delta_line > 0 else c - prev_char
        rel_tokens.extend([delta_line, delta_char, length, t, m])
        prev_line, prev_char = l, c
    return rel_tokens

# --- Diagnostics ---
def validate_wikilinks(text: str) -> List[Diagnostic]:
    refresh_caches()
    if not ZK_NOTES_CACHE: return []
    
    valid_titles = {n.get('title').lower() for n in ZK_NOTES_CACHE if n.get('title')}
    valid_filenames = {os.path.basename(n.get('path')).lower() for n in ZK_NOTES_CACHE if n.get('path')}
    
    diags = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        for m in re.finditer(r'\[\[(.*?)\]\]', line):
            link = m.group(1).split('|')[0].strip()
            link_low = link.lower()
            if link_low not in valid_titles and f"{link_low}.md" not in valid_filenames:
                diags.append(Diagnostic(
                    range=Range(start=Position(line=i, character=m.start()), 
                                end=Position(line=i, character=m.end())),
                    message=f"Broken wikilink: [[{link}]]",
                    severity=DiagnosticSeverity.Warning,
                    source="zettel-lsp",
                    code="broken-link"
                ))
    return diags

def validate_citations(text: str) -> List[Diagnostic]:
    refresh_caches()
    if not BIB_LIBRARY: return []
    
    valid_keys = {e.key for e in BIB_LIBRARY.entries if hasattr(e, 'key')}
    diags = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        # Match @citation_key (avoiding trailing punctuation like . or ,)
        for m in re.finditer(r'@([a-zA-Z0-9_:.-]+[a-zA-Z0-9_:-])|@([a-zA-Z0-9_:-]+)', line):
            key = m.group(1) or m.group(2)
            # Skip common false positives if any, but usually @ starts citations
            if key not in valid_keys:
                diags.append(Diagnostic(
                    range=Range(start=Position(line=i, character=m.start()), 
                                end=Position(line=i, character=m.end())),
                    message=f"Unknown citation key: @{key}",
                    severity=DiagnosticSeverity.Warning,
                    source="zettel-lsp",
                    code="unknown-citation"
                ))
    return diags

def run_lint_draft(text: str) -> List[Diagnostic]:
    try:
        lint_diags = lint_draft.lint_text(text)
        lsp_diags = []
        for d in lint_diags:
            sev = DiagnosticSeverity.Error if d.severity == "error" else DiagnosticSeverity.Warning
            lsp_diags.append(Diagnostic(
                range=Range(start=Position(line=d.line-1, character=d.col-1),
                            end=Position(line=(d.end_line or d.line)-1, character=(d.end_col or d.col+5)-1)),
                message=d.message,
                severity=sev,
                source="draftlint",
                code=d.code
            ))
        return lsp_diags
    except Exception:
        return []

def publish_diagnostics(uri: str, text: str):
    diags = []
    diags.extend(validate_wikilinks(text))
    diags.extend(validate_citations(text))
    diags.extend(run_lint_draft(text))
    server.publish_diagnostics(uri, diags)

# --- Hover ---
@server.feature(TEXT_DOCUMENT_HOVER)
def hover(params: SemanticTokensParams):
    document = server.workspace.get_document(params.text_document.uri)
    pos = params.position
    lines = document.source.splitlines()
    if pos.line >= len(lines): return None
    line = lines[pos.line]
    
    # 1. Check for wikilink hover
    for m in re.finditer(r'\[\[(.*?)\]\]', line):
        if m.start() <= pos.character <= m.end():
            link = m.group(1).split('|')[0].strip().lower()
            refresh_caches()
            note = next((n for n in ZK_NOTES_CACHE if n.get('title','').lower() == link or os.path.basename(n.get('path','')).lower() == f"{link}.md"), None)
            if note:
                content = f"**{note.get('title')}**\n\nPath: `{note.get('path')}`\nTags: {', '.join(note.get('tags', []))}"
                return Hover(contents=MarkupContent(kind=MarkupKind.Markdown, value=content))

    # 2. Check for citation hover
    for m in re.finditer(r'@([a-zA-Z0-9_:.-]+)', line):
        if m.start() <= pos.character <= m.end():
            key = m.group(1)
            refresh_caches()
            entry = next((e for e in BIB_LIBRARY.entries if hasattr(e, 'key') and e.key == key), None)
            if entry:
                author = bib_utils.get_author_bib(entry)
                year = bib_utils.get_year(entry)
                title = bib_utils.get_val(entry, 'title')
                content = f"**{author} ({year})**\n\n_{title}_"
                return Hover(contents=MarkupContent(kind=MarkupKind.Markdown, value=content))

    # 3. Check for wordcount hover (on headings)
    if line.startswith('#'):
        try:
            # We calculate breakdown for the whole file and then find this section
            # This is slightly inefficient but good enough for hover
            root = draftdown.parse_markdown(document.source)
            def find_section(node, target_title):
                if node.title in target_title: return node
                for c in node.children:
                    res = find_section(c, target_title)
                    if res: return res
                return None
            
            section = find_section(root, line.strip('# '))
            if section:
                content = f"**Section: {section.title}**\n\nWords: {section.own_word_count} (Total: {section.total_word_count})"
                return Hover(contents=MarkupContent(kind=MarkupKind.Markdown, value=content))
        except Exception:
            pass

    return None

# --- Code Actions ---
@server.feature(TEXT_DOCUMENT_CODE_ACTION)
def code_action(params: CodeActionParams):
    items = []
    doc = server.workspace.get_document(params.text_document.uri)
    lines = doc.source.splitlines()
    
    # Check for CriticMarkup under the cursor
    line = lines[params.range.start.line]
    pos = params.range.start.character
    
    # 1. Accept Addition
    for m in draftdown.RE_CRITIC_ADD.finditer(line):
        if m.start() <= pos <= m.end():
            content = m.group(1)
            items.append(CodeAction(
                title=f"Accept Addition: {content[:20]}...",
                kind=CodeActionKind.RefactorRewrite,
                edit=WorkspaceEdit(
                    document_changes=[
                        TextDocumentEdit(
                            text_document=OptionalVersionedTextDocumentIdentifier(uri=doc.uri, version=doc.version),
                            edits=[TextEdit(
                                range=Range(start=Position(line=params.range.start.line, character=m.start()),
                                            end=Position(line=params.range.start.line, character=m.end())),
                                new_text=content
                            )]
                        )
                    ]
                )
            ))
            
    # 2. Accept Deletion (Remove it)
    for m in draftdown.RE_CRITIC_DEL.finditer(line):
        if m.start() <= pos <= m.end():
            items.append(CodeAction(
                title="Accept Deletion (Remove)",
                kind=CodeActionKind.RefactorRewrite,
                edit=WorkspaceEdit(
                    document_changes=[
                        TextDocumentEdit(
                            text_document=OptionalVersionedTextDocumentIdentifier(uri=doc.uri, version=doc.version),
                            edits=[TextEdit(
                                range=Range(start=Position(line=params.range.start.line, character=m.start()),
                                            end=Position(line=params.range.start.line, character=m.end())),
                                new_text=""
                            )]
                        )
                    ]
                )
            ))
            
    return items

# --- Events ---
@server.feature(TEXT_DOCUMENT_DID_OPEN)
def did_open(params):
    doc = server.workspace.get_document(params.text_document.uri)
    publish_diagnostics(params.text_document.uri, doc.source)

@server.feature(TEXT_DOCUMENT_DID_CHANGE)
def did_change(params):
    doc = server.workspace.get_document(params.text_document.uri)
    publish_diagnostics(params.text_document.uri, doc.source)

@server.feature(TEXT_DOCUMENT_SEMANTIC_TOKENS_FULL, SemanticTokensLegend(
    token_types=TOKEN_TYPES,
    token_modifiers=TOKEN_MODIFIERS
))
def semantic_tokens(params: SemanticTokensParams):
    document = server.workspace.get_document(params.text_document.uri)
    data = encode_semantic_tokens(document.source)
    return SemanticTokens(data=data)

if __name__ == "__main__":
    server.start_io()
