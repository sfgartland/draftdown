"""Regression tests for wordcount_toc's counting rules."""

import json
import subprocess
import sys
from pathlib import Path

import draftdown
import wordcount_toc
from wordcount_toc import compute_breakdown, count_words


def test_wordcount_module_reexports_shared_engine():
    assert wordcount_toc.count_words is draftdown.count_words
    assert wordcount_toc.compute_breakdown is draftdown.compute_breakdown
    assert wordcount_toc.parse_markdown is draftdown.parse_markdown


def test_plain_prose():
    assert count_words("one two three four")[0] == 4


def test_inline_draftnote_excluded():
    text = "one two `? a comment here` three four"
    assert count_words(text)[0] == 4


def test_adjacent_draftnotes_do_not_swallow_prose():
    # Regression: with lookaround-guarded backtick matching, two adjacent
    # `? ...` spans mispaired and the prose after them was deleted.
    text = "Alpha beta `? note one``? note two` gamma delta epsilon zeta `? note three` eta theta."
    assert count_words(text)[0] == 8


def test_html_comments_excluded():
    text = "one two <!-- hidden words here --> three"
    assert count_words(text)[0] == 3


def test_proper_footnote_counted_in_total_but_bucketed():
    text = "body word.\n\n[^a]: footnote of five words here\n"
    filtered, _ = count_words(text)
    breakdown = compute_breakdown(text)
    assert breakdown["proper_footnotes"] == 5
    # body: "body word" (marker line removed from body bucket)
    assert breakdown["body"] == 2
    # total includes both buckets, and nothing else: count_words now drops
    # footnote reference markers, as compute_breakdown always did, so the two
    # reconcile exactly (it used to overcount by one token per reference).
    assert filtered == breakdown["body"] + breakdown["proper_footnotes"]


def test_inline_code_excluded():
    text = "one `code span` two"
    assert count_words(text)[0] == 2


def test_backticks_inside_fenced_draftnote_do_not_leak_into_body():
    """Regression: the inline-code pass used to run before fence extraction, so a
    draftnote containing backticks had its fence chewed and the whole block was
    counted as body prose (420 phantom words in the RePaper draft at 0063281)."""
    text = (
        "body one two.\n\n"
        "```draftnote\n"
        "see `[^some-footnote]` and a nested `? inner note` here\n"
        "```\n\n"
        "body three four.\n"
    )
    breakdown = compute_breakdown(text)
    assert breakdown["body"] == 6          # "body one two" + "body three four"
    assert breakdown["draftnotes"] > 0     # the note is bucketed, not leaked
    assert count_words(text)[0] == 6


def test_crlf_fences_are_recognised():
    """The vault lives on a Windows mount; a trailing \\r must not defeat fencing."""
    text = "a b c\r\n\r\n```draftnote\r\nnote words here\r\n```\r\n\r\nd e f\r\n"
    breakdown = compute_breakdown(text)
    assert breakdown["body"] == 6
    assert breakdown["draftnotes"] == 3


def test_tilde_fence_does_not_close_backtick_fence():
    """A closing fence must match the opening fence character."""
    text = "a b\n\n```draftnote\nnote one\n~~~\nnote two\n```\n\nc d\n"
    breakdown = compute_breakdown(text)
    assert breakdown["body"] == 4          # only "a b" and "c d"
    assert breakdown["draftnotes"] == 4    # both note lines stay inside


def test_toc_total_reconciles_with_breakdown():
    """Total must equal body + named footnotes (headings included in both)."""
    import wordcount_toc as w
    text = "## Heading Two Words\n\nbody one two.\n\n[^a]: footnote of five words here\n"
    root = w.parse_markdown(text)
    breakdown = compute_breakdown(text)
    assert root.total_word_count == breakdown["body"] + breakdown["proper_footnotes"]


def test_json_cli_total_reconciles_with_breakdown():
    script = Path(wordcount_toc.__file__)
    text = (
        "---\ntitle: Metadata Words\n---\n\n"
        "## Heading [10/20]\n\n"
        "Body compound-word.[^n]\n\n"
        "[^n]: Named footnote words.\n"
    )
    result = subprocess.run(
        [sys.executable, str(script), "--json"],
        input=text,
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(result.stdout)
    breakdown = payload["breakdown"]
    assert payload["total"] == breakdown["body"] + breakdown["proper_footnotes"]
