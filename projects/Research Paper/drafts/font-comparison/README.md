# Title page / body font comparison

Three full `--final` builds of the current working copy (12,545 words), identical
except for the fonts. Compare page 1 against pages 3ff.

The starting point: the title page is Helvetica (standing in for KU Leuven's
Univers), the body is Latin Modern Roman — two unrelated typefaces.

| File | Title page | Body | Pages |
|---|---|---|---|
| `1-serif-titlepage.pdf` | Latin Modern Roman | Latin Modern Roman | 34 |
| `2-sans-body.pdf` | Helvetica | Helvetica | 34 |
| `3-superfamily-libertinus.pdf` | Libertinus Sans | Libertinus Serif | 32 |

In all three the letterhead address block stays sans, since it reads as part of
the logo lockup rather than as document text.

## 1 — Title page adopts the body font

The whole document is one typeface. Most conservative option, and it makes the
title page unmistakably part of the paper. The cost is that the title page stops
looking like the KU Leuven form it recreates: the docx sets this page in Univers,
and a Latin Modern title next to the KU LEUVEN wordmark reads as a different
kind of document.

Make permanent: `\renewcommand{\kutitlefont}{\rmfamily}` in the preamble, or
change the default in `templates/titlepage-kuleuven.tex`.

## 2 — Body adopts the title page font

The other direction. Consistent, and the title page keeps its official look, but
a 12,500-word philosophical argument set in Helvetica is hard going: no italic
contrast to speak of, and long measures in a neutral grotesque tire the eye.
Included for completeness rather than as a real contender.

Make permanent: `\renewcommand{\familydefault}{\sfdefault}` in the preamble.

## 3 — One superfamily (suggested)

Libertinus Serif for the body, Libertinus Sans for the title page. The two are
siblings from one design, so the serif/sans distinction stays — official-looking
title page, readable body — without the two halves looking unrelated. It also
sets more economically: 32 pages against 34, with the same word count, and it
reads better on screen than Latin Modern.

The caveat: Libertinus Sans is a humanist sans, not a Univers-style grotesque, so
it departs from KU Leuven house style a little more than Helvetica does.

Make permanent: `\usepackage{libertinus}` in the template preamble, next to the
commented-out `xcharter` / `newtx` lines.

### Variation on 3

If house-style fidelity on the title page matters more than the sibling
relationship: keep Helvetica (or TeX Gyre Heros, a closer Univers match) on the
title page and give the body a text serif that pairs well with a grotesque —
XCharter or Source Serif. Not built here; ask if you want to see it.
