import quotebank_lint as ql

BANK = """# Quote Bank — Test Paper

## @marionBG
source: Marion, Being Given (Kosky trans.)

### pp. 199-203
> The saturated phenomenon exceeds...

### p. 225
> A second quotation...

## @kantCPR

### pp. 207-218
> In all appearances, the real...
"""


def test_parse_quote_bank():
    bank = ql.parse_quote_bank(BANK)
    assert bank == {
        "marionBG": [(199, 203), (225, 225)],
        "kantCPR": [(207, 218)],
    }


def test_ok_citation_passes():
    errors, warnings = ql.check("Text [@marionBG, p. 200].", BANK)
    assert errors == [] and warnings == []


def test_range_citation_within_bank_range_passes():
    errors, _ = ql.check("Text [@kantCPR, pp. 210-212].", BANK)
    assert errors == []


def test_unknown_key_errors():
    errors, _ = ql.check("Text [@nietzsche1887, p. 12].", BANK)
    assert len(errors) == 1 and "@nietzsche1887" in errors[0]


def test_uncovered_page_errors():
    errors, _ = ql.check("Text [@marionBG, p. 300].", BANK)
    assert len(errors) == 1 and "p. 300" in errors[0]


def test_pageless_citation_warns_not_errors():
    errors, warnings = ql.check("Text [@marionBG].", BANK)
    assert errors == [] and len(warnings) == 1


def test_multi_citation_bracket():
    errors, _ = ql.check("Text [@marionBG, p. 200; @kantCPR, p. 208].", BANK)
    assert errors == []


def test_code_spans_fences_and_footnote_refs_ignored():
    draft = (
        "Real [@marionBG, p. 200].\n"
        "`? draft note citing [@fake1999, p. 1]`\n"
        "```draftnote\nmentions [@fake2000, p. 2]\n```\n"
        "A footnote ref[^n1].\n"
        "\n"
        "[^n1]: note text [@kantCPR, p. 208].\n"
    )
    errors, warnings = ql.check(draft, BANK)
    assert errors == [] and warnings == []
