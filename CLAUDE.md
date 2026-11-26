# Claude Code Instructions for `skill-router`

Read [LLM_SETUP.md](./LLM_SETUP.md) for the complete setup and maintenance workflow.

Key rules:
- Use `python skill_router.py` (Python 3.9+ standard library only, no external dependencies).
- Default to non-destructive Index Mode unless the user asks for Vault Mode (`park`). Always run `--dry-run` before moving skill directories.
- Run `python skill_router.py verify` and `python -m unittest discover -s tests -v` to confirm everything works.
