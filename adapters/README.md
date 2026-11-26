# LLM Adapter Reference

`skill_router.py install --target <name>` injects **only** the compact Category Directory (`ROUTER.md`) into each tool's native always-on instruction mechanism. All adapters are idempotent and reversible via `uninstall`.

| Target | Default destination | Mechanism | Uninstall behavior |
| :--- | :--- | :--- | :--- |
| `claude` | `~/.claude/CLAUDE.md` | Upserts delimited block (`<!-- skill-router:start/end -->`) | Removes only the delimited block |
| `codex` | `~/.codex/AGENTS.md` | Upserts delimited block (`<!-- skill-router:start/end -->`) | Removes only the delimited block |
| `antigravity` | `~/.gemini/config/plugins/skill-router/` | Writes `plugin.json` + `rules/AGENTS.md` (uses rules budget, 0 skills added) | Deletes plugin folder |
| `cursor` | `<workspace>/.cursor/rules/skill-router.mdc` | Writes `.mdc` rule with `alwaysApply: true` | Deletes `.mdc` file |
| `windsurf` | `<workspace>/.windsurf/rules/skill-router.md` | Writes rule file | Deletes `.md` file |
| `copilot` | `<workspace>/.github/copilot-instructions.md` | Upserts delimited block | Removes only the delimited block |
| `generic` | `<workspace>/AGENTS.md` | Upserts delimited block (works for OpenCode, Cline, Gemini CLI, Aider, etc.) | Removes only the delimited block |

## Overriding Destination Path

Every target supports `--path <custom-path>` and `--workspace <dir>`:

```bash
# Project-scoped Claude setup
python skill_router.py install --target claude --path ./CLAUDE.md

# Custom Cline / Aider / Gemini rule file
python skill_router.py install --target generic --path ./.clinerules
```

## Sandbox & File-Read Notes

For Stage 2 (reading `categories/<slug>.md`) and Stage 3 (reading `SKILL.md`) to work seamlessly:
- **Global setup (`~/.skill-router`):** Works directly in Claude Code, Antigravity, Cursor, Windsurf, and unsandboxed/home-readable agents.
- **Strict workspace-only sandboxes:** Place the index inside your workspace (`--index-dir ./.skill-router --workspace .`) and add `.skill-router/` to your project's `.gitignore` (or commit it to share with your team).
