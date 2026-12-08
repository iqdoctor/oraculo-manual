# Skills CLI installation and listing verification

## Previous public verification snapshot

The recorded public check applies to the pre-revision package at commit `c5f4cde1fbba8e1972d01801241c43eeec59cf8f`; it is historical evidence, not verification of the current working tree.

The observed command was:

```sh
npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global --agent codex --yes
```

The CLI reported `Installation complete`, installing to `~/.agents/skills/oraculo-manual` and linking the skill for Codex. The global listing (`npx skills ls -g --json`) showed `oraculo-manual` as tracked from `iqdoctor/oraculo-manual`. At that revision, the installed `SKILL.md`, `index.md`, and `maxims.md` matched the repository copies and no PDF was installed.

The direct page [`https://skills.sh/iqdoctor/oraculo-manual/oraculo-manual`](https://skills.sh/iqdoctor/oraculo-manual/oraculo-manual) returned HTTP 200 after one redirect to `https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual`. Its rendered title was `oraculo-manual — iqdoctor/oraculo-manual`; the page linked the repository and the then-current `index.md`/`maxims.md`. Skills.sh search and list API queries returned HTTP 401 `authentication_required` because they require a Vercel OIDC bearer token; no API-search success was claimed.

## Current revision status

This revision replaces `index.md` and `maxims.md` with a title-only index in `SKILL.md` and `maxims.txt`. Local installation parity and the live skills.sh page/search behavior must be rechecked after the revised repository is published. Do not treat the previous snapshot above as evidence that the revised files are installed or indexed.
