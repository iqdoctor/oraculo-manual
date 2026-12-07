# Skills CLI installation and listing verification

## Global Codex installation

The observed install command was:

```sh
npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global --agent codex --yes
```

The CLI reported `Installation complete`, installing to
`~/.agents/skills/oraculo-manual` and linking the skill for Codex. The global
listing (`npx skills ls -g --json`) showed `oraculo-manual` as tracked from
`iqdoctor/oraculo-manual`. The installed `SKILL.md`, `index.md`, and
`maxims.md` matched the repository copies; the installed directory contained
no PDF.

## Public skills.sh listing

The direct listing page
[`https://skills.sh/iqdoctor/oraculo-manual/oraculo-manual`](https://skills.sh/iqdoctor/oraculo-manual/oraculo-manual)
returned HTTP 200 after one redirect to
`https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual`. Its rendered
title was `oraculo-manual — iqdoctor/oraculo-manual`; the page displayed the
description beginning “Retrieve and navigate the exact 300 English maxims
from Baltasar Gracián's The Art of Worldly Wisdom (Joseph Jacobs, 1892)” and
GitHub source links to the repository, `index.md`, and `maxims.md`.

The skills.sh search and list API queries were not verified: both returned
HTTP 401 `authentication_required` and specify that a Vercel OIDC bearer token
is required. No API-search or API-catalog success is claimed.
