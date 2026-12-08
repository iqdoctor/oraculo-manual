# Status

_Updated 2026-12-08 · Codex_

## Test
- [x] Acknowledgements wording and linked names: `python3 -m pytest -q -p no:cacheprovider tests/test_readme.py` — 4 passed in tmux session `oraculo-manual-close-tests`; `git diff --check` passed. _(«Создай навык по максимам» · 08/12/2026)_
- [ ] Recheck the [skills.sh listing](https://www.skills.sh/iqdoctor/oraculo-manual/oraculo-manual) after the platform refreshes its snapshot. Last verified stale on 2026-12-08 10:04 UTC; expected: current published skill content.

## Unblock
Nothing.

## Pending
- Await a reply from the skills.sh maintainers to project comments on [#2245](https://github.com/vercel-labs/skills/issues/2245#issuecomment-7518485169), [#780](https://github.com/vercel-labs/skills/issues/780#issuecomment-7518493184), [#783](https://github.com/vercel-labs/skills/issues/783#issuecomment-7518493920), and [#2359](https://github.com/vercel-labs/skills/issues/2359#issuecomment-7521230418). Recheck the page when they respond; no deadline. _(«Создай навык по максимам» · 08/12/2026)_

## Decisions
- Preserve all 300 maxim heading/body strings against the pinned source. `maxims.txt` is canonical, with only blank-line record separators; do not reflow as Markdown. Lookup is by number, exact title, and topic number lists.
- Keep `AvantPrince_` as the exact linked account spelling in Acknowledgements. Public comments were limited to open, systemic reports of stale skills.sh snapshots; do not blanket-comment on unrelated listing errors.

## Last change
Latest source change `a389ec8` shortened the Acknowledgements links. Executor-subagent comments were posted and verified as `iqdoctor` on #2245, #780, #783, and #2359; the #2359 comment addresses page freshness only, not audit results. The installed skill files (`SKILL.md`, `maxims.txt`, `agents/openai.yaml`) match the repository copy.

## Next session
Check for replies to the four issue comments and recheck the skills.sh detail page; respond to maintainer follow-up if needed. Do not reopen source-fidelity or maxims-format decisions without new requirements.
