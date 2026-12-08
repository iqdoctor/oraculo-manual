# Skills CLI installation and listing verification

## Previous public verification snapshot

The recorded public check applies to the pre-revision package at commit `c5f4cde1fbba8e1972d01801241c43eeec59cf8f`; it is historical evidence, not verification of the current working tree.

The observed command was:

```sh
npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global --agent codex --yes
```

The CLI reported `Installation complete`, installing to `~/.agents/skills/oraculo-manual` and linking the skill for Codex. The global listing (`npx skills ls -g --json`) showed `oraculo-manual` as tracked from `iqdoctor/oraculo-manual`. At that revision, the installed `SKILL.md`, `index.md`, and `maxims.md` matched the repository copies and no PDF was installed.

The direct page [`https://skills.sh/iqdoctor/oraculo-manual/oraculo-manual`](https://skills.sh/iqdoctor/oraculo-manual/oraculo-manual) returned HTTP 200 after one redirect to `https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual`. Its rendered title was `oraculo-manual — iqdoctor/oraculo-manual`; the page linked the repository and the then-current `index.md`/`maxims.md`. Skills.sh search and list API queries returned HTTP 401 `authentication_required` because they require a Vercel OIDC bearer token; no API-search success was claimed.

## Published revision verification — 2026-12-08

The revised package is published at `iqdoctor/oraculo-manual`, commit `ed88cc086fe7ab2e86b8ad7bad14d9f2f01d2161`.

### Local install

The existing global install was refreshed from its tracked GitHub source with:

```sh
npx --yes skills update oraculo-manual --global --yes
```

The Skills CLI reported `Updated 1 skill(s)`. `npx --yes skills ls -g --json` listed `oraculo-manual` as `tracked`, sourced from `iqdoctor/oraculo-manual`, at `~/.agents/skills/oraculo-manual`. SHA/content comparison confirmed the installed `SKILL.md`, `maxims.txt`, and `agents/openai.yaml` match the repository. The install contains no PDF, EPUB, docs, `index.md`, or `maxims.md`.

### Public listing and search

- The public detail page [`https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual`](https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual) returned HTTP 200. Its page title was `oraculo-manual — iqdoctor/oraculo-manual` and its description advertised retrieval and navigation for the exact 300 English maxims.
- The requested search URL [`https://www.skills.sh/?q=oraculo-manual`](https://www.skills.sh/?q=oraculo-manual) returned HTTP 200 after redirecting to `/search?q=oraculo-manual`. The page's public search endpoint (`/api/search?q=oraculo-manual&limit=100`) returned HTTP 200, `count: 1`, and the exact result ID `iqdoctor/oraculo-manual/oraculo-manual` (`source: iqdoctor/oraculo-manual`, `skillId: oraculo-manual`).

Thus the revised public page, anonymous search discovery, and local installation were verified independently; local install success is not being used as a proxy for skills.sh discovery. The earlier HTTP 401 search/API observation above pertains only to the pre-revision verification attempt and is superseded by this current result.
