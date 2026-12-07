# Skill authoring and packaging notes

Guidance reviewed for this repository:

- [Anthropic: Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) recommends concise, well-structured skills, clear trigger descriptions, and progressive disclosure so references are loaded only when needed.
- [OpenAI: Build skills](https://learn.chatgpt.com/docs/build-skills?kbid=111697) specifies a `SKILL.md` with `name` and `description`, and notes that concise, scoped descriptions aid implicit selection. The [OpenAI skill-creator guidance](https://github.com/openai/skills/blob/main/skills/.system/skill-creator/SKILL.md) recommends keeping the entry instructions essential and pointing to resources when needed.
- [skills.sh CLI reference](https://www.skills.sh/docs/cli) documents `npx skills add <owner/repo>` and states anonymous telemetry is on by default for ranking, including skill name, files, and timestamp; users can opt out with `DISABLE_TELEMETRY=1`.

This skill uses a concise, discriminating frontmatter description and a small `SKILL.md`; it points to an index for conceptual navigation and one on-demand searchable `maxims.md` resource for exact two-line records. The installable folder contains no PDF. After publication, install the skill with `npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global`; the explicit skill selector targets this skill in the repository. The CLI's documented telemetry behavior and opt-out are noted in the root README.
