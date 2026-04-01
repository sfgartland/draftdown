#!/usr/bin/env python3
"""
Grammar correction script for academic philosophical writing.

Sends text to an LLM for correction, then computes a deterministic word-diff
and renders changes as CriticMarkup for interactive review.

Usage:
  echo "text" | python3 grammar_correct.py          # stdin mode (Helix pipe)
  python3 grammar_correct.py my_note.md              # file mode
  python3 grammar_correct.py --backend claude FILE    # use Claude CLI
  python3 grammar_correct.py --restore my_note.md    # restore from backup
"""

import sys
import os
import re
import argparse
import subprocess
import logging
import difflib
from datetime import datetime

# Logging to temp file for debugging Helix pipe issues
LOG_FILE = "/tmp/grammar_correct.log"
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ZK_ROOT = os.path.join(SCRIPT_DIR, "..")

DEFAULT_SYSTEM_PROMPT = """\
You are a grammar and spelling correction assistant for academic philosophical writing.
Correct grammar, spelling, punctuation, and awkward phrasing in the provided text.
Return ONLY the corrected text. Do not add explanations, comments, or formatting markers.
Preserve the original structure, paragraph breaks, and markdown formatting.
Do not change technical terminology, proper nouns, or intentional stylistic choices."""


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

def load_config():
    """Load grammar config from .config/zllm.toml, falling back to defaults."""
    config_path = os.path.join(ZK_ROOT, ".config", "zllm.toml")
    cfg = {}
    try:
        import tomllib
        with open(config_path, "rb") as f:
            cfg = tomllib.load(f)
    except (FileNotFoundError, ImportError):
        pass

    grammar = cfg.get("grammar", {})
    ai = cfg.get("ai", {})
    return {
        "backend": grammar.get("backend", "openrouter"),
        "model": grammar.get("model", ai.get("model", "google/gemini-3-flash-preview")),
    }


def load_env():
    """Load .env files for API keys."""
    for path in [os.path.join(ZK_ROOT, ".env"), os.path.join(SCRIPT_DIR, ".env")]:
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, value = line.split("=", 1)
                    value = value.strip().strip("\"'")
                    os.environ.setdefault(key.strip(), value)


# ---------------------------------------------------------------------------
# Word-diff → CriticMarkup
# ---------------------------------------------------------------------------

def tokenize(text):
    """Split text into alternating word/whitespace tokens, preserving everything."""
    return re.findall(r"\S+|\s+", text)


def compute_critic_markup(original, corrected):
    """Compute word-level diff and render as CriticMarkup.

    Leading/trailing whitespace is preserved from the original but excluded
    from the diff so that newlines added by Helix's pipe or stripped by the
    LLM don't produce spurious empty additions/deletions.
    """
    if original == corrected:
        return original

    # Separate leading/trailing whitespace — these are artefacts of piping
    # and should not participate in the diff.
    leading = re.match(r"^\s*", original).group()
    trailing_match = re.search(r"\s*$", original)
    trailing = trailing_match.group() if trailing_match else ""
    orig_body = original[len(leading) : len(original) - len(trailing)] if trailing else original[len(leading):]
    corr_body = corrected.strip()

    if orig_body == corr_body:
        return original

    orig_tokens = tokenize(orig_body)
    corr_tokens = tokenize(corr_body)
    sm = difflib.SequenceMatcher(None, orig_tokens, corr_tokens, autojunk=False)

    result = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            result.append("".join(orig_tokens[i1:i2]))
        elif op == "replace":
            old = "".join(orig_tokens[i1:i2])
            new = "".join(corr_tokens[j1:j2])
            result.append("{~~" + old + "~>" + new + "~~}")
        elif op == "insert":
            result.append("{++" + "".join(corr_tokens[j1:j2]) + "++}")
        elif op == "delete":
            result.append("[--" + "".join(orig_tokens[i1:i2]) + "--]")

    return leading + "".join(result) + trailing


# ---------------------------------------------------------------------------
# LLM backends
# ---------------------------------------------------------------------------

def call_llm(backend, model, text, system_prompt):
    """Dispatch to the appropriate LLM backend. Returns corrected text."""
    if backend == "openrouter":
        return _call_openrouter(model, text, system_prompt)
    elif backend == "gemini":
        return _call_gemini_cli(text, system_prompt)
    elif backend == "claude":
        return _call_claude_cli(text, system_prompt)
    else:
        raise ValueError(f"Unknown backend: {backend}")


def _call_openrouter(model, text, system_prompt):
    from openai import OpenAI

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not found in environment")

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
    )
    result = response.choices[0].message.content.strip()

    # Strip markdown code fences if the LLM wrapped its output
    if result.startswith("```"):
        lines = result.splitlines()
        if len(lines) > 2:
            result = "\n".join(lines[1:-1]).strip()

    return result


def _call_gemini_cli(text, system_prompt):
    prompt = system_prompt + "\n\n" + text
    result = subprocess.run(
        ["gemini", "-o", "text"],
        input=prompt,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"gemini-cli failed: {result.stderr}")
    return result.stdout.strip()


def _call_claude_cli(text, system_prompt):
    prompt = system_prompt + "\n\n" + text
    result = subprocess.run(
        ["claude", "--print", "--output-format", "text"],
        input=prompt,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"claude-cli failed: {result.stderr}")
    return result.stdout.strip()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def log_error_and_exit(msg, original_text):
    """Log error and print original text so Helix doesn't lose the selection."""
    logging.error(msg)
    if original_text:
        print(original_text, end="")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Grammar correction with LLM + word-diff → CriticMarkup.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="File to correct (omit for stdin)")
    parser.add_argument(
        "--backend",
        choices=["openrouter", "gemini", "claude"],
        help="LLM backend (default: from config)",
    )
    parser.add_argument("--model", help="Model override (default: from config)")
    parser.add_argument("--prompt", help="Custom system prompt")
    parser.add_argument(
        "--restore",
        action="store_true",
        help="Restore file from its .grammar-bak backup",
    )

    args = parser.parse_args()
    load_env()
    config = load_config()

    backend = args.backend or config["backend"]
    model = args.model or config["model"]
    system_prompt = args.prompt or DEFAULT_SYSTEM_PROMPT

    # --- Restore mode ---
    if args.restore:
        if not args.file:
            print("Error: --restore requires a file argument", file=sys.stderr)
            sys.exit(1)
        bak_path = args.file + ".grammar-bak"
        if not os.path.exists(bak_path):
            print(f"Error: no backup found at {bak_path}", file=sys.stderr)
            sys.exit(1)
        import shutil
        shutil.copy2(bak_path, args.file)
        print(f"Restored {args.file} from {bak_path}")
        return

    # --- Read input ---
    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: file not found: {args.file}", file=sys.stderr)
            sys.exit(1)
        with open(args.file, "r", encoding="utf-8") as f:
            text = f.read()
        logging.info(f"File mode: {args.file}")
    else:
        if sys.stdin.isatty():
            parser.print_help()
            sys.exit(0)
        text = sys.stdin.read()
        logging.info("Stdin mode")

    if not text.strip():
        logging.warning("No text provided")
        if not args.file:
            print(text, end="")
        return

    # --- Call LLM ---
    logging.info(f"Calling LLM: backend={backend}, model={model}")
    try:
        corrected = call_llm(backend, model, text, system_prompt)
    except Exception as e:
        log_error_and_exit(f"LLM error: {e}", text if not args.file else None)
        return  # unreachable, but makes the flow clear

    logging.info("LLM response received")

    # --- Compute word-diff ---
    markup = compute_critic_markup(text, corrected)

    # --- Output ---
    if args.file:
        # Save backup
        bak_path = args.file + ".grammar-bak"
        with open(bak_path, "w", encoding="utf-8") as f:
            f.write(text)
        logging.info(f"Backup saved to {bak_path}")

        # Write markup over file
        with open(args.file, "w", encoding="utf-8") as f:
            f.write(markup)
        logging.info(f"Markup written to {args.file}")

        # Launch interactive review in Kitty
        review_script = os.path.join(SCRIPT_DIR, "review_markup.py")
        if os.path.exists(review_script):
            subprocess.Popen(
                [
                    "kitty",
                    "--title",
                    f"Review: {os.path.basename(args.file)}",
                    "--hold",
                    sys.executable,
                    review_script,
                    args.file,
                ],
                start_new_session=True,
            )
    else:
        # Stdin mode: save original as safety net, print markup to stdout
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safety_path = f"/tmp/grammar_original_{ts}.txt"
        try:
            with open(safety_path, "w", encoding="utf-8") as f:
                f.write(text)
            logging.info(f"Original saved to {safety_path}")
        except Exception as e:
            logging.warning(f"Could not save original: {e}")

        print(markup, end="")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
