# Status

_Updated 2026-12-08 · Codex_

## Test
- [x] Acknowledgements wording and linked names: `python3 -m pytest -q -p no:cacheprovider tests/test_readme.py` — 4 passed in tmux session `oraculo-manual-close-tests`; `git diff --check` passed. _(«Создай навык по максимам» · 08/12/2026)_
- [ ] Recheck the [skills.sh listing](https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual) after the platform refreshes its snapshot. The last check showed stale content; expected: the current published skill listing.

## Unblock
- Decide whether to authorize a public comment on [upstream issue #2245](https://github.com/vercel-labs/skills/issues/2245) asking skills.sh to refresh `iqdoctor/oraculo-manual`. **Recommend:** hold until explicit approval. Options: authorize the comment / drop the request. No comment has been posted. _(«Создай навык по максимам» · 08/12/2026)_

## Pending
Nothing else.

## Decisions
- Preserve all 300 maxim heading/body strings against the pinned source. `maxims.txt` is canonical, with only blank-line record separators; do not reflow as Markdown. Lookup is by number, exact title, and topic number lists.
- Keep `AvantPrince_` as the exact linked account spelling in Acknowledgements. Do not submit a public comment or reindex request without explicit approval.

## Last change
`a389ec8` shortened the Acknowledgements links; published to `origin/main`. Before this handoff, `main` matched `origin/main` and the worktree was clean. The installed skill files (`SKILL.md`, `maxims.txt`, `agents/openai.yaml`) match the repository copy.

## Next session
Recheck the skills.sh detail page. If the user authorizes it, post a concise reproduction/refresh request on issue #2245; otherwise drop it. Do not reopen source-fidelity or maxims-format decisions without new requirements.
