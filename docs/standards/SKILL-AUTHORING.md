# Skill authoring and packaging notes

Guidance reviewed for this repository:

- [Anthropic: Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) recommends concise, well-structured skills, clear trigger descriptions, and progressive disclosure so references are loaded only when needed.
- [OpenAI: Build skills](https://learn.chatgpt.com/docs/build-skills?kbid=111697) specifies a `SKILL.md` with `name` and `description`; the bundled [skill-creator guidance](https://github.com/openai/skills/blob/main/skills/.system/skill-creator/SKILL.md) recommends concise, scoped entry instructions and validation. Product-specific `agents/openai.yaml` can provide a UI-facing display name distinct from the portable technical skill name.
- [skills.sh CLI reference](https://www.skills.sh/docs/cli) documents `npx skills add <owner/repo>` and says anonymous telemetry is on by default for ranking, including skill name, files, and timestamp; users can opt out with `DISABLE_TELEMETRY=1`.

This skill follows the portable Agent Skills identifier `oraculo-manual` and uses `agents/openai.yaml` for the visible title **Oráculo Manual**. Its `SKILL.md` keeps the compact instructions, bibliographic metadata, topic map, and 300-entry title-only Maxim Index together. The complete exact text is in one searchable `maxims.txt` file, with 300 two-line records; topics are editorial navigation metadata, not source text. The skill folder excludes PDFs, EPUBs, and repository documentation.

Install the published skill with:

```sh
npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global --agent codex --yes
```

After installation, search the full-text data with `rg -n -A1 '^42\.' maxims.txt` or `rg -n -A1 '^42\. Born to Command\.' maxims.txt`. This documentation is maintained in `docs/standards/`; source binaries and validation reports are maintained separately in `docs/sources/`.
