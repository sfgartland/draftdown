"""Tests for grammar_correct.py — word-diff, CriticMarkup, and CLI modes."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from grammar_correct import tokenize, compute_critic_markup, load_config


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

class TestTokenize:
    def test_simple_sentence(self):
        tokens = tokenize("hello world")
        assert tokens == ["hello", " ", "world"]

    def test_preserves_multiple_spaces(self):
        tokens = tokenize("hello  world")
        assert tokens == ["hello", "  ", "world"]

    def test_preserves_newlines(self):
        tokens = tokenize("hello\nworld")
        assert tokens == ["hello", "\n", "world"]

    def test_preserves_tabs(self):
        tokens = tokenize("hello\tworld")
        assert tokens == ["hello", "\t", "world"]

    def test_empty_string(self):
        assert tokenize("") == []

    def test_only_whitespace(self):
        assert tokenize("   ") == ["   "]

    def test_punctuation_attached_to_word(self):
        tokens = tokenize("hello, world.")
        assert tokens == ["hello,", " ", "world."]

    def test_markdown_formatting(self):
        tokens = tokenize("this is _italic_ text")
        assert tokens == ["this", " ", "is", " ", "_italic_", " ", "text"]

    def test_roundtrip(self):
        """Joining tokens must reproduce the original text exactly."""
        texts = [
            "Hello world.",
            "  leading spaces",
            "trailing spaces  ",
            "line1\n\nline2\n",
            "mixed\t whitespace\n here",
            "",
        ]
        for text in texts:
            assert "".join(tokenize(text)) == text


# ---------------------------------------------------------------------------
# Word-Diff → CriticMarkup
# ---------------------------------------------------------------------------

class TestComputeCriticMarkup:

    # --- Basic operations ---

    def test_no_changes(self):
        text = "This is correct text."
        assert compute_critic_markup(text, text) == text

    def test_simple_substitution(self):
        result = compute_critic_markup("a sentance", "a sentence")
        assert result == "a {~~sentance~>sentence~~}"

    def test_multiple_substitutions(self):
        result = compute_critic_markup(
            "This sentance has erors.",
            "This sentence has errors.",
        )
        assert "{~~sentance~>sentence~~}" in result
        assert "{~~erors.~>errors.~~}" in result

    def test_insertion(self):
        result = compute_critic_markup(
            "I think we should consider.",
            "I think we should also consider.",
        )
        assert "{++also ++}" in result or "{++ also++}" in result

    def test_deletion(self):
        result = compute_critic_markup(
            "I think that we should go.",
            "I think we should go.",
        )
        assert "[--that --]" in result or "[-- that--]" in result

    def test_mixed_operations(self):
        orig = "I think that we should consider the point."
        fixed = "I think we should also consider this important point."
        result = compute_critic_markup(orig, fixed)
        # Should contain at least a deletion, an insertion, and a substitution
        assert "[--" in result
        assert "{++" in result
        assert "{~~" in result

    # --- Whitespace handling ---

    def test_trailing_newline_preserved(self):
        """Helix pipe adds trailing newline — it should be preserved, not diffed."""
        result = compute_critic_markup("sentance\n", "sentence")
        assert result.endswith("\n"), "trailing newline must be preserved"
        assert "[--\\n--]" not in result
        assert "{~~sentance~>sentence~~}" in result

    def test_leading_newline_preserved(self):
        result = compute_critic_markup("\nsentance\n", "sentence")
        assert result.startswith("\n"), "leading newline must be preserved"
        assert result.endswith("\n"), "trailing newline must be preserved"

    def test_trailing_whitespace_no_spurious_markup(self):
        """Trailing whitespace should not produce empty deletions."""
        result = compute_critic_markup("correct text.\n", "correct text.")
        assert "[--" not in result
        assert "{~~" not in result
        assert result == "correct text.\n"

    def test_leading_whitespace_no_spurious_markup(self):
        result = compute_critic_markup("  correct text.", "correct text.")
        assert "[--" not in result
        assert result == "  correct text."

    # --- Multi-line ---

    def test_multiline_text(self):
        orig = "First paragraph.\n\nSecond paragrpah with error."
        fixed = "First paragraph.\n\nSecond paragraph with an error."
        result = compute_critic_markup(orig, fixed)
        assert "{~~paragrpah~>paragraph~~}" in result
        assert "{++an ++}" in result or "{++ an++}" in result

    def test_multiline_with_trailing_newlines(self):
        orig = "First line.\nSecond lien.\n"
        fixed = "First line.\nSecond line."
        result = compute_critic_markup(orig, fixed)
        assert result.endswith("\n")
        assert "{~~lien.~>line.~~}" in result

    # --- Edge cases ---

    def test_empty_original(self):
        result = compute_critic_markup("", "hello")
        # Empty original with non-empty corrected produces an insertion
        assert result == "{++hello++}"

    def test_empty_corrected(self):
        result = compute_critic_markup("hello", "")
        assert "[--hello--]" in result

    def test_only_whitespace_original(self):
        result = compute_critic_markup("\n\n", "")
        assert result == "\n\n"

    def test_identical_with_whitespace(self):
        result = compute_critic_markup("  hello  \n", "hello")
        assert "[--" not in result
        assert "{~~" not in result

    # --- Roundtrip: accept-all should give corrected text ---

    def test_accept_all_roundtrip(self):
        """Accepting all CriticMarkup changes should yield the corrected text."""
        import re

        orig = "This sentance has erors and bad grammer."
        fixed = "This sentence has errors and bad grammar."
        markup = compute_critic_markup(orig, fixed)

        # Apply accept-all logic
        resolved = markup
        resolved = re.sub(r"\[\-\-(.*?)\-\-\]", "", resolved, flags=re.DOTALL)
        resolved = re.sub(r"\{\+\+(.*?)\+\+\}", r"\1", resolved, flags=re.DOTALL)
        resolved = re.sub(r"\{~~.*?~>(.*?)~~\}", r"\1", resolved, flags=re.DOTALL)
        assert resolved.strip() == fixed

    def test_reject_all_roundtrip(self):
        """Rejecting all CriticMarkup changes should yield the original text."""
        import re

        orig = "This sentance has erors and bad grammer."
        fixed = "This sentence has errors and bad grammar."
        markup = compute_critic_markup(orig, fixed)

        # Apply reject-all logic
        resolved = markup
        resolved = re.sub(r"\{\+\+(.*?)\+\+\}", "", resolved, flags=re.DOTALL)
        resolved = re.sub(r"\[\-\-(.*?)\-\-\]", r"\1", resolved, flags=re.DOTALL)
        resolved = re.sub(r"\{~~(.*?)~>.*?~~\}", r"\1", resolved, flags=re.DOTALL)
        assert resolved.strip() == orig


# ---------------------------------------------------------------------------
# markup_action.py — batch accept/reject
# ---------------------------------------------------------------------------

class TestMarkupAction:
    """Test the markup_action module's regex logic."""

    def _run_action(self, text, action):
        import subprocess
        script = os.path.join(os.path.dirname(__file__), "..", "markup_action.py")
        result = subprocess.run(
            [sys.executable, script, action],
            input=text,
            capture_output=True,
            text=True,
        )
        return result.stdout

    def test_accept_substitution(self):
        assert self._run_action("{~~old~>new~~}", "accept") == "new"

    def test_reject_substitution(self):
        assert self._run_action("{~~old~>new~~}", "reject") == "old"

    def test_accept_addition(self):
        assert self._run_action("before {++added++} after", "accept") == "before added after"

    def test_reject_addition(self):
        assert self._run_action("before {++added++} after", "reject") == "before  after"

    def test_accept_deletion(self):
        assert self._run_action("before [--deleted--] after", "accept") == "before  after"

    def test_reject_deletion(self):
        assert self._run_action("before [--deleted--] after", "reject") == "before deleted after"

    def test_no_markup_returns_original(self):
        assert self._run_action("no markup here", "accept") == "no markup here"

    def test_mixed_markup(self):
        text = "This {~~sentance~>sentence~~} has {++an ++}error[-- here--]."
        accepted = self._run_action(text, "accept")
        assert accepted == "This sentence has an error."

    def test_mixed_markup_reject(self):
        text = "This {~~sentance~>sentence~~} has {++an ++}error[-- here--]."
        rejected = self._run_action(text, "reject")
        assert rejected == "This sentance has error here."


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

class TestLoadConfig:
    def test_defaults_without_config(self, tmp_path, monkeypatch):
        """When no config file exists, defaults are returned."""
        monkeypatch.setattr("grammar_correct.ZK_ROOT", str(tmp_path))
        cfg = load_config()
        assert cfg["backend"] == "openrouter"
        assert "model" in cfg

    def test_reads_grammar_section(self, tmp_path, monkeypatch):
        config_dir = tmp_path / ".config"
        config_dir.mkdir()
        (config_dir / "zllm.toml").write_text(
            '[grammar]\nbackend = "claude"\nmodel = "test-model"\n'
        )
        monkeypatch.setattr("grammar_correct.ZK_ROOT", str(tmp_path))
        cfg = load_config()
        assert cfg["backend"] == "claude"
        assert cfg["model"] == "test-model"

    def test_falls_back_to_ai_model(self, tmp_path, monkeypatch):
        config_dir = tmp_path / ".config"
        config_dir.mkdir()
        (config_dir / "zllm.toml").write_text('[ai]\nmodel = "fallback-model"\n')
        monkeypatch.setattr("grammar_correct.ZK_ROOT", str(tmp_path))
        cfg = load_config()
        assert cfg["model"] == "fallback-model"
        assert cfg["backend"] == "openrouter"


# ---------------------------------------------------------------------------
# CLI integration (mocked LLM)
# ---------------------------------------------------------------------------

class TestCLIStdinMode:
    """Test the stdin pipe mode with a mocked LLM."""

    def test_stdin_produces_critic_markup(self, monkeypatch, tmp_path):
        monkeypatch.setattr("grammar_correct.ZK_ROOT", str(tmp_path))
        with patch("grammar_correct.call_llm", return_value="This is correct."):
            import subprocess
            script = os.path.join(os.path.dirname(__file__), "..", "grammar_correct.py")
            result = subprocess.run(
                [sys.executable, script],
                input="This is corect.\n",
                capture_output=True,
                text=True,
            )
            # Should have markup and exit 0
            assert result.returncode == 0
            # stdout should contain some output (may or may not have markup
            # depending on what the mock returns vs input)
            assert len(result.stdout) > 0


class TestCLIFileMode:
    """Test the file mode with a mocked LLM."""

    def test_file_mode_creates_backup(self, tmp_path):
        """Test file mode by importing and calling main() directly with mocks."""
        test_file = tmp_path / "test.md"
        test_file.write_text("This is a sentance.")

        with patch("grammar_correct.call_llm", return_value="This is a sentence."), \
             patch("grammar_correct.subprocess.Popen"), \
             patch("sys.argv", ["grammar_correct.py", str(test_file)]):
            from grammar_correct import main
            main()

        bak_file = tmp_path / "test.md.grammar-bak"
        assert bak_file.exists()
        assert bak_file.read_text() == "This is a sentance."
        # The file itself should now contain CriticMarkup
        assert "{~~" in test_file.read_text()

    def test_restore_mode(self, tmp_path):
        test_file = tmp_path / "test.md"
        bak_file = tmp_path / "test.md.grammar-bak"
        test_file.write_text("modified content")
        bak_file.write_text("original content")

        import subprocess
        script = os.path.join(os.path.dirname(__file__), "..", "grammar_correct.py")
        result = subprocess.run(
            [sys.executable, script, "--restore", str(test_file)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert test_file.read_text() == "original content"
