#!/usr/bin/env python3
"""Create a new synthesis document in the staging/ folder."""

import os
import subprocess
import argparse
from zk_utils import (
    ZK_ROOT, ZK_BINARY,
    select_tags, format_tags_for_frontmatter,
    finalize_field, format_wikilinks_for_frontmatter,
    slugify, get_zk_notes,
)

STAGING_DIR = os.path.join(ZK_ROOT, "staging")


def select_upstream_notes():
    """Interactive selection of upstream notes via fzf."""
    notes = get_zk_notes(extra_args=["--sort", "modified-", "--limit", "200"])
    if not notes:
        return []

    choices = []
    lookup = {}
    for n in notes:
        title = n.get("title", "").replace("\n", " ").replace("\r", " ").strip()
        path = n.get("path", "")
        label = f"{path} | {title}"
        choices.append(label)
        lookup[label] = path

    try:
        from iterfzf import iterfzf
        print("Select upstream notes (TAB to multi-select):")
        selected = iterfzf(
            choices,
            multi=True,
            __extra__=["--height=40%", "--layout=reverse"],
        )
    except Exception:
        raw = input("Upstream note paths (comma-separated): ").strip()
        return [p.strip() for p in raw.split(",") if p.strip()]

    if not selected:
        return []

    if isinstance(selected, str):
        selected = [selected]

    return [lookup[s] for s in selected if s in lookup]


def select_mentioned_thinkers():
    """Interactive selection of mentioned thinkers from existing author notes."""
    notes = get_zk_notes(
        extra_args=["--metadata", "subtype=author", "--sort", "title"]
    )
    existing = [n.get("title", "") for n in notes if n.get("title")]

    try:
        from iterfzf import iterfzf
        print("Select mentioned thinkers (TAB to multi-select, type new ones):")
        result = iterfzf(
            existing,
            multi=True,
            print_query=True,
            __extra__=["--height=40%", "--layout=reverse"],
        )
    except Exception:
        raw = input("Mentioned thinkers (comma-separated): ").strip()
        return [t.strip() for t in raw.split(",") if t.strip()]

    thinkers = []
    if isinstance(result, tuple):
        query, selections = result
        if selections:
            thinkers.extend(selections if isinstance(selections, list) else [selections])
        if query:
            for t in query.split(","):
                t = t.strip()
                if t and t not in thinkers:
                    thinkers.append(t)
    elif isinstance(result, list):
        thinkers = result
    elif isinstance(result, str):
        thinkers = [result]

    return thinkers


def main():
    parser = argparse.ArgumentParser(description="Create a new synthesis document.")
    parser.add_argument("--title", help="Synthesis title (without 'Synthesis:' prefix)")
    parser.add_argument("--topic", help="Short description of what the synthesis explores")
    parser.add_argument("--model", help="LLM model that generated the synthesis", default="Claude opus-4.6")
    parser.add_argument("--tags", help="Tags, comma-separated")
    parser.add_argument("--upstream", help="Upstream note paths, comma-separated")
    parser.add_argument("--thinkers", help="Mentioned thinkers, comma-separated")
    parser.add_argument("--description", help="One-line description for the note")
    parser.add_argument("--no-edit", action="store_true", help="Don't open in editor after creation")
    parser.add_argument("--dry-run", action="store_true", help="Print the command without executing")
    args = parser.parse_args()

    interactive = not args.no_edit

    # --- Title ---
    title = args.title
    if not title and interactive:
        title = finalize_field("Title", "", prompt_prefix="Synthesis title")
    if not title:
        print("No title provided. Aborting.")
        return

    # --- Topic ---
    topic = args.topic
    if not topic and interactive:
        topic = input("Topic (what does this synthesis explore?): ").strip() or title
    elif not topic:
        topic = title

    # --- Model ---
    model = args.model

    # --- Tags ---
    if args.tags:
        tags = [t.strip() for t in args.tags.split(",")]
    elif interactive:
        tags = select_tags()
    else:
        tags = []
    tags_str = format_tags_for_frontmatter(tags) if tags else ""

    # --- Upstream ---
    if args.upstream:
        upstream_paths = [p.strip() for p in args.upstream.split(",")]
    elif interactive:
        upstream_paths = select_upstream_notes()
    else:
        upstream_paths = []
    upstream_str = format_wikilinks_for_frontmatter(upstream_paths) if upstream_paths else ""

    # --- Mentioned thinkers ---
    if args.thinkers:
        thinkers = [t.strip() for t in args.thinkers.split(",")]
    elif interactive:
        thinkers = select_mentioned_thinkers()
    else:
        thinkers = []
    thinkers_str = format_wikilinks_for_frontmatter(thinkers) if thinkers else ""

    # --- Description ---
    description = args.description or ""

    # --- Build zk new command ---
    slug = slugify(title)
    filename = f"synthesis-{slug}"

    cmd = [
        ZK_BINARY, "new",
        "--template", "synthesis.md",
        "--title", title,
        "--extra", f"tags={tags_str}",
        "--extra", f"upstream={upstream_str}",
        "--extra", f"mentioned_thinkers={thinkers_str}",
        "--extra", f"description={description}",
        "--extra", f"model={model}",
        "--extra", f"topic={topic}",
        "--print-path",
        "staging",
    ]

    if args.no_edit:
        cmd.append("--no-input")

    if args.dry_run:
        print("Would run:")
        print(" ".join(cmd))
        return

    print(f"\nCreating synthesis: {filename}")
    result = subprocess.run(cmd, cwd=ZK_ROOT)

    if result.returncode != 0:
        print(f"Error creating note (exit code {result.returncode})")
    else:
        print("Synthesis document created.")


if __name__ == "__main__":
    main()
