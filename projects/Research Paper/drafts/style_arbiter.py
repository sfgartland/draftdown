#!/usr/bin/env python3
"""Mechanical style metrics for the adversarial revision loop.

Usage:
    python style_arbiter.py <file.md>           # human-readable report
    python style_arbiter.py <file.md> --json    # machine-readable JSON
    python style_arbiter.py <file.md> --compare <prev.json>  # diff against prior run
"""

import json
import re
import sys
from pathlib import Path

BANNED_WORDS = [
    "delve", "tapestry", "nuanced", "multifaceted", "underscore",
    "moreover", "ultimately", "thereby",
]

CONCLUSION_PATTERNS = [
    r"^In conclusion,?",
    r"^Thus, we see",
    r"^To conclude,?",
    r"^In summary,?",
    r"^As we have seen,?",
    r"^It is therefore clear that",
    r"^Ultimately,?",
    r"^Finally, it should be noted",
    r"^In the final analysis,?",
    r"^As has been demonstrated,?",
]

# Antithesis ("not X but Y" / "X, not Y" / "rather than") — a genuine dialectical
# move, but over-used it becomes a monotone drone. We count, not ban.
ANTITHESIS_PATTERNS = [
    r"\bnot\b[^.;,]{1,45}?\bbut\b",       # not X but Y
    r",\s+not\s+\w",                       # X, not Y
    r"\brather than\b",
    r"\bnot merely\b",
    r"\bnot simply\b",
]

# A "snap" landing = a paragraph-final sentence of <= this many words.
SNAP_LANDING_MAX = 5

# Signposting — prose that narrates its own structure instead of enacting it.
# Some cross-reference is load-bearing; density is the defect.
SIGNPOST_PATTERNS = [
    r"\bthis (section|paragraph|chapter) (must|will|reads|asks|turns|develops|takes up)\b",
    r"\bthe (question|task|aim) (of|that) (this|the) (section|remainder|paper)\b",
    r"\bis §[0-9.]+'?s? (question|task|concern)\b",
    r"\bwhat .{0,40}? conditions is the (task|question) of\b",
    r"\bwe (will|now|must|shall) (turn|first|show|see|develop|consider|begin)\b",
    r"\bin (what follows|the (following|remainder))\b",
    r"\bthe (rest|remainder) of (this|the) (paper|section)\b",
    r"\bas (we|i) (have )?(seen|noted|argued|saw|showed)\b",
]


def count_banned_words(text: str) -> dict:
    """Count occurrences of each banned word (case-insensitive, word boundaries)."""
    results = {}
    for word in BANNED_WORDS:
        count = len(re.findall(rf"\b{word}\b", text, re.IGNORECASE))
        if count:
            results[word] = count
    return results


def find_conclusion_endings(paragraphs: list[str]) -> list[str]:
    """Find paragraphs ending with conclusion-flavored sentences."""
    endings = []
    for para in paragraphs:
        sentences = re.split(r"(?<=[.!?])\s+", para.strip())
        if not sentences:
            continue
        last = sentences[-1].strip()
        for pattern in CONCLUSION_PATTERNS:
            if re.match(pattern, last, re.IGNORECASE):
                endings.append(last[:80] + ("..." if len(last) > 80 else ""))
                break
    return endings


def get_sentences(text: str) -> list[str]:
    """Split text into sentences (handles abbreviations roughly)."""
    raw = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in raw if s.strip() and len(s.split()) >= 2]


def get_paragraphs(text: str) -> list[str]:
    """Split text into non-empty paragraphs."""
    return [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]


def count_antitheses(text: str) -> int:
    """Count antithesis constructions ('not X but Y', ', not Y', 'rather than')."""
    return sum(len(re.findall(p, text, re.IGNORECASE)) for p in ANTITHESIS_PATTERNS)


def count_em_dashes(text: str) -> int:
    """Count em-dashes (rendered as -- in this draft's convention, plus real —)."""
    return len(re.findall(r"--|—", text))


def count_crossrefs(text: str) -> int:
    """Count in-text section cross-references (§3, §2.2, ...), ignoring headings.

    Knitting the argument together needs some; one every ~70 words is bookkeeping."""
    n = 0
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue  # skip markdown section headers
        n += len(re.findall(r"§\s?[0-9]", line))
    return n


def count_signposts(text: str) -> int:
    """Count phrases that narrate the text's own structure rather than enact it."""
    return sum(len(re.findall(p, text, re.IGNORECASE)) for p in SIGNPOST_PATTERNS)


def opener_top_share(sentences: list[str]) -> tuple[str, float]:
    """Most common first word across sentences, and its share (0-1).

    High share = monotonous openers (e.g. every sentence starting "The")."""
    if not sentences:
        return ("", 0.0)
    openers = [s.split()[0].strip("\"'_*").lower() for s in sentences if s.split()]
    if not openers:
        return ("", 0.0)
    from collections import Counter
    word, n = Counter(openers).most_common(1)[0]
    return (word, n / len(openers))


def max_short_run(sentences: list[str], short_thresh: int = 8) -> int:
    """Longest run of consecutive short (< short_thresh words) sentences.

    Long runs = staccato / choppy stretches."""
    best = run = 0
    for s in sentences:
        if len(s.split()) < short_thresh:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def count_snap_landings(paragraphs: list[str]) -> int:
    """Paragraphs ending on a very short declarative (<= SNAP_LANDING_MAX words).

    A few are good; many in a row is a mannerism."""
    n = 0
    for para in paragraphs:
        sents = [s for s in re.split(r"(?<=[.!?])\s+", para.strip()) if s.strip()]
        if not sents:
            continue
        last = sents[-1]
        # ignore headings / list items / quote markers
        if last.lstrip().startswith(("#", "-", ">", "|")):
            continue
        if 0 < len(last.split()) <= SNAP_LANDING_MAX:
            n += 1
    return n


def per_1000(count: int, word_count: int) -> float:
    """Density per 1000 words, rounded."""
    return round(count / word_count * 1000, 1) if word_count else 0.0


def compute_metrics(text: str) -> dict:
    """Compute all style metrics for a text."""
    paragraphs = get_paragraphs(text)
    sentences = get_sentences(text)

    # Banned words
    banned = count_banned_words(text)
    banned_total = sum(banned.values())

    # Conclusion endings
    conclusion_endings = find_conclusion_endings(paragraphs)

    # Sentence metrics
    sent_lengths = [len(s.split()) for s in sentences]
    short_sents = sum(1 for l in sent_lengths if l < 8)
    long_sents = sum(1 for l in sent_lengths if l > 35)
    sent_length_std = (
        round(__import__("statistics").stdev(sent_lengths), 1)
        if len(sent_lengths) > 1
        else 0
    )

    # Paragraph metrics
    para_sent_counts = [len(re.split(r"(?<=[.!?])\s+", p.strip())) for p in paragraphs]
    # Drop empty counts
    para_sent_counts = [c for c in para_sent_counts if c > 0]
    short_paras = sum(1 for c in para_sent_counts if c < 2)
    long_paras = sum(1 for c in para_sent_counts if c > 8)
    para_len_std = (
        round(__import__("statistics").stdev(para_sent_counts), 1)
        if len(para_sent_counts) > 1
        else 0
    )

    # Word count
    word_count = len(text.split())

    # Tic / rhythm metrics (densities per 1000 words where it aids comparison)
    antithesis_n = count_antitheses(text)
    em_dash_n = count_em_dashes(text)
    opener_word, opener_share = opener_top_share(sentences)
    short_run = max_short_run(sentences)
    snap_landings = count_snap_landings(paragraphs)
    crossref_n = count_crossrefs(text)
    signpost_n = count_signposts(text)
    # Share of sentences that are very short — an all-short distribution is as
    # monotone as an all-long one.
    short_share = round(short_sents / len(sentences), 2) if sentences else 0

    return {
        "word_count": word_count,
        "paragraph_count": len(paragraphs),
        "sentence_count": len(sentences),
        "banned_words": banned,
        "banned_total": banned_total,
        "conclusion_endings": conclusion_endings,
        "conclusion_total": len(conclusion_endings),
        "sent_length_mean": round(sum(sent_lengths) / len(sent_lengths), 1) if sent_lengths else 0,
        "sent_length_std": sent_length_std,
        "short_sentences": short_sents,
        "long_sentences": long_sents,
        "short_share": short_share,
        "para_sent_mean": round(sum(para_sent_counts) / len(para_sent_counts), 1) if para_sent_counts else 0,
        "para_len_std": para_len_std,
        "short_paragraphs": short_paras,
        "long_paragraphs": long_paras,
        # rhythm / tics
        "antithesis_total": antithesis_n,
        "antithesis_density": per_1000(antithesis_n, word_count),
        "em_dash_total": em_dash_n,
        "em_dash_density": per_1000(em_dash_n, word_count),
        "opener_top_word": opener_word,
        "opener_top_share": round(opener_share, 2),
        "max_short_run": short_run,
        "snap_landings": snap_landings,
        "crossref_total": crossref_n,
        "crossref_density": per_1000(crossref_n, word_count),
        "signpost_total": signpost_n,
    }


def format_report(metrics: dict, label: str = "") -> str:
    """Format metrics as a human-readable report."""
    title = f"Style Metrics{f' — {label}' if label else ''}"
    lines = [
        "=" * 50,
        title,
        "=" * 50,
        f"Words: {metrics['word_count']} | Paragraphs: {metrics['paragraph_count']} | Sentences: {metrics['sentence_count']}",
        "",
    ]

    # Banned words
    if metrics["banned_words"]:
        lines.append(f"🚫 Banned words ({metrics['banned_total']}):")
        for word, count in sorted(metrics["banned_words"].items()):
            lines.append(f"   {word}: {count}")
    else:
        lines.append("✅ No banned words")
    lines.append("")

    # Conclusion endings
    if metrics["conclusion_endings"]:
        lines.append(f"⚠️  Conclusion-flavored paragraph endings ({metrics['conclusion_total']}):")
        for ending in metrics["conclusion_endings"]:
            lines.append(f"   \"{ending}\"")
    else:
        lines.append("✅ No conclusion-flavored endings")
    lines.append("")

    # Sentence asymmetry
    lines.append(f"📏 Sentences — mean length: {metrics['sent_length_mean']} words (σ={metrics['sent_length_std']})")
    lines.append(f"   Very short (<8 words): {metrics['short_sentences']}")
    lines.append(f"   Very long (>35 words): {metrics['long_sentences']}")
    if metrics['short_sentences'] == 0:
        lines.append("   ⚠️  No very short sentences — prose may lack punch")
    if metrics['long_sentences'] == 0:
        lines.append("   ⚠️  No very long sentences — asymmetry missing")
    lines.append("")

    # Paragraph asymmetry
    lines.append(f"📐 Paragraphs — mean: {metrics['para_sent_mean']} sentences (σ={metrics['para_len_std']})")
    lines.append(f"   Very short (<2 sentences): {metrics['short_paragraphs']}")
    lines.append(f"   Very long (>8 sentences): {metrics['long_paragraphs']}")
    if metrics['short_paragraphs'] == 0:
        lines.append("   ⚠️  No very short paragraphs — monotone rhythm")
    if metrics['long_paragraphs'] == 0:
        lines.append("   ⚠️  No very long paragraphs — lacks structural depth")
    lines.append("")

    # Tics / rhythm — the over-revision detectors
    lines.append("🎭 Tics & rhythm (over-revision detectors):")
    lines.append(
        f"   Antithesis ('not X but Y'): {metrics['antithesis_total']} "
        f"({metrics['antithesis_density']}/1k words)"
    )
    if metrics["antithesis_density"] > 6.0:
        lines.append("   ⚠️  Antithesis drone — convert some 'not X but Y' to direct assertion (target ≲5/1k)")
    lines.append(
        f"   Em-dashes: {metrics['em_dash_total']} ({metrics['em_dash_density']}/1k words)"
    )
    if metrics["em_dash_density"] > 18.0:
        lines.append("   ⚠️  Em-dash-heavy — convert some appositive dashes to commas/colons/stops")
    lines.append(
        f"   Most common opener: \"{metrics['opener_top_word']}\" "
        f"({int(metrics['opener_top_share'] * 100)}% of sentences)"
    )
    if metrics["opener_top_share"] > 0.30:
        lines.append("   ⚠️  Opener monotony — vary sentence openings (subordinate clause, participle, image)")
    lines.append(f"   Longest run of consecutive short sentences: {metrics['max_short_run']}")
    if metrics["max_short_run"] >= 4:
        lines.append("   ⚠️  Staccato run — let a sustained sentence break the chop")
    lines.append(f"   Paragraphs ending on a ≤5-word 'snap': {metrics['snap_landings']} / {metrics['paragraph_count']}")
    if metrics["paragraph_count"] and metrics["snap_landings"] / metrics["paragraph_count"] > 0.33:
        lines.append("   ⚠️  Snap-landing mannerism — end some paragraphs on a long trailing sentence")
    lines.append(f"   Share of very-short sentences: {int(metrics['short_share'] * 100)}%")
    if metrics["short_share"] > 0.40:
        lines.append("   ⚠️  Distribution skewed short — brevity is not the goal; restore some long breaths")
    lines.append(
        f"   Section cross-refs (§): {metrics['crossref_total']} "
        f"({metrics['crossref_density']}/1k words)"
    )
    if metrics["crossref_density"] > 8.0:
        lines.append("   ⚠️  Cross-reference bookkeeping — drop the § tag where the point can just be stated (target ≲8/1k)")
    lines.append(f"   Signpost phrases ('this section asks…', 'as we have seen'): {metrics['signpost_total']}")
    if metrics["signpost_total"] > 3:
        lines.append("   ⚠️  Signposting — enact the move instead of narrating it")
    lines.append("")
    lines.append("=" * 50)

    return "\n".join(lines)


def compute_delta(current: dict, previous: dict) -> dict:
    """Compute deltas between two metric runs."""
    delta = {}
    for key in current:
        if key == "banned_words":
            prev_words = previous.get(key, {})
            curr_words = current[key]
            all_words = set(curr_words) | set(prev_words)
            for w in all_words:
                d = curr_words.get(w, 0) - prev_words.get(w, 0)
                if d != 0:
                    delta[f"banned_{w}"] = d
        elif key == "conclusion_endings":
            pass  # Compare totals instead
        elif isinstance(current[key], (int, float)):
            prev_val = previous.get(key, 0)
            d = current[key] - prev_val
            if d != 0:
                delta[key] = d
    return delta


def format_delta(delta: dict) -> str:
    """Format deltas as a human-readable summary."""
    lines = ["--- Delta from previous ---"]
    improvements = {k: v for k, v in delta.items() if _is_improvement(k, v)}
    regressions = {k: v for k, v in delta.items() if not _is_improvement(k, v)}
    if improvements:
        lines.append("Improvements:")
        for k, v in sorted(improvements.items()):
            lines.append(f"  + {k}: {v}")
    if regressions:
        lines.append("Regressions:")
        for k, v in sorted(regressions.items()):
            lines.append(f"  - {k}: {v}")
    if not improvements and not regressions:
        lines.append("  (no change)")
    return "\n".join(lines)


def _is_improvement(key: str, delta) -> bool:
    """Is this delta an improvement?

    Note: brevity is NOT rewarded. The old version treated lower mean sentence
    length and more short sentences/paragraphs as monotonically good, which
    drives prose toward the punchy/choppy monotony this tool now flags. Here,
    the tic metrics are defects (lower better), variance and the *long* counts
    reward range, and the short counts and mean length are neutral."""
    # Lower is better: violations and over-revision tics
    lower_is_better = {
        "banned_total", "conclusion_total",
        "antithesis_total", "antithesis_density",
        "em_dash_total", "em_dash_density",
        "opener_top_share", "max_short_run", "snap_landings", "short_share",
        "crossref_total", "crossref_density", "signpost_total",
    }
    if key.startswith("banned_"):
        return delta < 0
    if key in lower_is_better:
        return delta < 0
    # Higher is better: variance and the under-represented long registers (range)
    if key in {"long_sentences", "long_paragraphs", "sent_length_std", "para_len_std"}:
        return delta > 0
    # Neutral: brevity is not a goal in itself, and word count is scope, not style
    if key in {"word_count", "sent_length_mean", "short_sentences", "short_paragraphs",
               "paragraph_count", "sentence_count"}:
        return True
    return delta > 0  # Default: more = better


def main():
    if len(sys.argv) < 2:
        print("Usage: python style_arbiter.py <file.md> [--json] [--compare <prev.json>]", file=sys.stderr)
        sys.exit(1)

    filepath = Path(sys.argv[1])
    if not filepath.exists():
        print(f"Error: {filepath} not found", file=sys.stderr)
        sys.exit(1)

    text = filepath.read_text()
    metrics = compute_metrics(text)

    output_json = "--json" in sys.argv
    compare_file = None
    if "--compare" in sys.argv:
        idx = sys.argv.index("--compare")
        if idx + 1 < len(sys.argv):
            compare_file = sys.argv[idx + 1]

    if output_json:
        output: dict = {"metrics": metrics}
        if compare_file:
            try:
                prev = json.loads(Path(compare_file).read_text())
                if "metrics" in prev:
                    prev = prev["metrics"]
                output["delta"] = compute_delta(metrics, prev)
            except (FileNotFoundError, json.JSONDecodeError) as e:
                output["delta_error"] = str(e)
        print(json.dumps(output, indent=2))
    else:
        label = filepath.stem
        print(format_report(metrics, label))
        if compare_file:
            try:
                prev = json.loads(Path(compare_file).read_text())
                if "metrics" in prev:
                    prev = prev["metrics"]
                delta = compute_delta(metrics, prev)
                print(format_delta(delta))
            except (FileNotFoundError, json.JSONDecodeError) as e:
                print(f"\n[Could not read comparison file: {e}]")
        print()


if __name__ == "__main__":
    main()
