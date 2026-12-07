---
name: oraculo-manual
description: Retrieve and navigate the exact 300 English maxims from Baltasar Gracián's The Art of Worldly Wisdom (Joseph Jacobs, 1892); use when looking up a maxim by number, title, or theme.
---

# Oráculo-Manual

Use [the context index](index.md) to navigate by maxim number, title, or theme. Cues are editorial navigation metadata, not quotations. For exact source wording, search [the complete maxim text](maxims.md) by printed number or exact title with `rg`; the file stores each maxim as a heading line followed by its complete body on one line. Read only the matched record where practical.

Examples (run from this skill directory):

- By number: `rg -n -A1 '^42\.' maxims.md`
- By exact title: `rg -n -A1 '^42\. Born to Command\.' maxims.md`

The records preserve the Global Grey English Joseph Jacobs (1892) wording, headings, and punctuation. To fit each entry into two logical lines, extraction normalizes Unicode to NFC and folds source line-break/space runs to one ASCII space; it does not paraphrase or modernize wording. The branded source PDF is not included.
