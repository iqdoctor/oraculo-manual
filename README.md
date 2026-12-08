# Oráculo Manual

An installable skill for navigating and retrieving all 300 English maxims by Baltasar Gracián. The repository and skill folder use the portable technical identifier `oraculo-manual`; the visible skill name is **Oráculo Manual**.

## Book card

The bibliographic details below follow the [Global Grey book card](https://www.globalgreyebooks.com/art-of-worldly-wisdom-ebook.html):

| Field | Details |
| --- | --- |
| Full title | *The Art of Worldly Wisdom* |
| Alternative title | *Oráculo Manual y Arte de Prudencia* |
| Author | Baltasar Gracián (1601–1658) |
| First published | 1647 |
| English translation | Joseph Jacobs (1892) |
| Subject | Practical philosophy and conduct of life |
| Key concepts | Prudence, discretion, and worldly wisdom |
| Available formats | PDF, EPUB, AZW3 (Kindle), Read Online — all free |
| Copyright status | Public domain, as listed by Global Grey |
| Cover artwork | Gabriël Metsu - *Man Writing a Letter* |
| Source | [Global Grey book card](https://www.globalgreyebooks.com/art-of-worldly-wisdom-ebook.html) |

The original was published in Spanish in 1647; this skill uses Joseph Jacobs’s 1892 English translation.

## Install and use the skill

Install the skill from the public repository with the [Skills CLI](https://www.skills.sh/docs/cli):

```sh
npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global --agent codex --yes
```

Installation makes the skill available locally; it does not by itself prove public listing or search discovery on skills.sh. See [the observed installation and listing checks](docs/standards/SKILLS-SH-VERIFICATION.md) for the recorded results and their limits.

Inside `skills/oraculo-manual/SKILL.md`, the **Maxim Index** lists the 300 source titles without bodies or editorial cues. The topic map is separate navigation metadata. The complete English text is in [`maxims.txt`](skills/oraculo-manual/maxims.txt), as 300 two-line records: an exact numbered source heading followed by that maxim’s complete body on one line, with one blank line between records. Search by number, exact title, or topic IDs from the repository root:

```sh
rg -n -A1 '^130\.' skills/oraculo-manual/maxims.txt
rg -n -A1 '^\d+\. Born to Command\.' skills/oraculo-manual/maxims.txt
rg -n -A1 '^(1|6|21|38|61|102|139|196|199|242|281|285)\.' skills/oraculo-manual/maxims.txt
```

`maxims.txt` remains the canonical format rather than a second Markdown corpus. It preserves numbered source headings as literal text for direct `rg` lookup. GitHub Flavored Markdown treats lines beginning with `N.` as ordered-list markers, which can auto-number or otherwise render headings as list items instead of literal source lines ([GFM list-item rules](https://github.github.com/gfm/#list-items)). Blank separators improve visual grouping while adding no markup to the source records. Only Unicode NFC and documented whitespace folding are applied to fit each record into two lines: spaces, tabs, line breaks, and nonbreaking spaces collapse to one ASCII space, and record boundaries are trimmed. Wording, capitalization, punctuation, and hyphens are not changed. The raw PDF and EPUB are compared before generation; the installable skill contains no source binaries or repository documentation.

Skills CLI documentation says anonymous telemetry is enabled by default for ranking and includes skill name, files, and timestamp. To opt out for an invocation, set `DISABLE_TELEMETRY=1` before running the CLI.

## Source files and guidance

The source and derivative files are kept outside the installable skill in [`docs/sources/`](docs/sources/SOURCES.md). The PDF is a disclosed, branding-free derivative: source pages 1 and 3 were removed, Global Grey URI annotations were removed from retained pages, and Global Grey document metadata was cleared; the other book pages remain in order. A sanitized EPUB candidate is included only when its branding audit and exact-text proof pass against both pinned raw sources; otherwise it is omitted, with the reason recorded in the [validation report](docs/sources/sanitized-epub-validation-report.json). The branded source PDF and EPUB are not tracked or redistributed. The source EPUB is available from [Global Grey](https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.epub).

See [source notes and validation](docs/sources/SOURCES.md) for hashes, normalization, sanitizer details, and reproducible checks. Skill-authoring and skills.sh guidance lives under [`docs/standards/`](docs/standards/SKILL-AUTHORING.md).

## Acknowledgements

This repository was inspired by AvantPrince <https://x.com/AvantPrince_> post <https://x.com/AvantPrince_/status/2129696378725040449>.
