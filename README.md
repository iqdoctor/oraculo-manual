# Oráculo-Manual

An installable skill for navigating and retrieving the 300 maxims in Baltasar Gracián's *The Art of Worldly Wisdom*. The work first appeared in 1647 as *Oráculo Manual y Arte de Prudencia*; this skill uses Joseph Jacobs's English translation (1892). See the [Global Grey book card](https://www.globalgreyebooks.com/art-of-worldly-wisdom-ebook.html) for the edition and available formats.

## Use the skill

Install from this repository with [the Skills CLI](https://www.skills.sh/docs/cli):

```sh
npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global
```

The skill keeps a compact [context index](skills/oraculo-manual/index.md) and a single [full-text file](skills/oraculo-manual/maxims.md). Use the index for theme navigation, then retrieve exact text by printed number or title. For example, from the repository root:

```sh
rg -n -A1 '^42\.' skills/oraculo-manual/maxims.md
rg -n -A1 '^42\. Born to Command\.' skills/oraculo-manual/maxims.md
```

Each record is stored as a heading line and its complete body on one line. The extraction folds source line-break whitespace to a single space; wording and punctuation are otherwise preserved. See [the skill instructions](skills/oraculo-manual/SKILL.md) and [source validation notes](docs/SOURCES.md).

The Skills CLI's documented install flow uses `npx skills add`. The CLI collects anonymous telemetry by default to rank skills; its documentation says the telemetry includes skill name, skill files, and timestamp, but not personal or device information. Set `DISABLE_TELEMETRY=1` to opt out.

See [Skills CLI installation and listing verification](docs/SKILLS-SH-VERIFICATION.md) for the observed global install, public listing, and API limitations.

## Source PDF derivative

[`docs/art-of-worldly-wisdom-joseph-jacobs-1892.pdf`](docs/art-of-worldly-wisdom-joseph-jacobs-1892.pdf) is a disclosed, sanitized derivative of the Global Grey PDF—not the unmodified original. Source pages 1 and 3 were removed, Global Grey URI annotations were removed from retained pages, and Global Grey references were cleared from document/XMP metadata. The other book pages are retained in order. The branded original PDF and EPUB are not included. See [docs/SOURCES.md](docs/SOURCES.md) for hashes, extraction details, and reproducible validation.

## Acknowledgements

This repository was inspired by [this X post](https://x.com/AvantPrince_/status/2129696378725040449).
