import pytest
import draftdown
import subprocess
import tempfile
import os

def test_inline_draftnote_transformation():
    # 1. Test Python Pre-processing
    raw_md = "This is some prose with an inline `? test note` in it."
    processed = draftdown.prepare_for_pandoc(raw_md)
    assert "[test note]{.draftnote-inline}" in processed

def test_fenced_draftnote_transformation():
    raw_md = "```draftnote\nThis is a block note.\n```"
    processed = draftdown.prepare_for_pandoc(raw_md)
    assert "::: draftnote" in processed
    assert "This is a block note." in processed

def test_criticmarkup_transformation():
    raw_md = "This is a {++test++}."
    processed = draftdown.prepare_for_pandoc(raw_md)
    assert "[test]{.criticIns}" in processed

def test_pandoc_lua_filter_integration():
    # 2. Test Pandoc + Lua compilation
    raw_md = "Body text. `? inline note`\n\n```draftnote\nBlock note\n```"
    
    processed = draftdown.prepare_for_pandoc(raw_md)
    
    # We must run this test in the drafts directory so it can find div-to-env.lua
    scripts_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    drafts_dir = os.path.abspath(os.path.join(scripts_dir, "..", "projects", "Research Paper", "drafts"))
    lua_filter = os.path.join(drafts_dir, "templates", "div-to-env.lua")
    
    # Write to a temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
        f.write(processed)
        tmp_name = f.name
        
    try:
        # Run pandoc to convert to LaTeX
        cmd = ["pandoc", tmp_name, "--lua-filter", lua_filter, "-t", "latex"]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        latex_out = result.stdout
        
        # Verify the Lua filter intercepted the Span and Div
        assert "\\draftfootnote{inline note}" in latex_out, "Inline note failed to compile to \\draftfootnote"
        assert "\\begin{draftnote}" in latex_out, "Block note failed to compile to \\begin{draftnote}"
        assert "Block note" in latex_out
        
    finally:
        os.remove(tmp_name)
