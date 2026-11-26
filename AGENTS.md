# Agent Instructions for `skill-router`

If the user asks you to set up, configure, refresh, benchmark, or uninstall `skill-router`:

1. Read [LLM_SETUP.md](./LLM_SETUP.md) and follow its steps verbatim.
2. Never run `park` (moving skill folders into the vault) without previewing `--dry-run` and confirming with the user first.
3. Always run `python skill_router.py verify` and `python skill_router.py bench` after building or modifying categories.
4. When contributing code to this repository, keep `skill_router.py` zero-dependency (Python 3.9+ stdlib only) and run `python -m unittest discover -s tests -v`.
