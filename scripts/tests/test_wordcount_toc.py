"""Regression tests for wordcount_toc's counting rules."""

from wordcount_toc import count_words, compute_breakdown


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
    # total includes both buckets
    assert filtered == breakdown["body"] + breakdown["proper_footnotes"] + 1  # +1: '[^a]' token 'a' counts in count_words


def test_inline_code_excluded():
    text = "one `code span` two"
    assert count_words(text)[0] == 2
