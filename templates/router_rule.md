# Two-Stage Skill Category Router (Portable Template)

All installed skills are indexed by category in `<INDEX_DIR>/categories/`.

## Mandatory Two-Stage Lookup Protocol

1. **Match categories first:** Before starting a domain-specific task, scan **only** the Category Directory below.
2. **Never open irrelevant categories:** Pick **only** the 1 (or at most 2) categories that clearly match the user's request. **Do NOT read, search, or list category files outside the relevant domain.** If no category fits, open zero category files.
3. **Read only the chosen category file:** Inspect its table of skill names, short descriptions, and exact `SKILL.md` filepaths.
4. **Load & execute the skill normally:** Read the exact `SKILL.md` filepath listed in that category and follow its instructions in full. Resolve any relative links (`./scripts/`, `./references/`, `./resources/`) relative to that `SKILL.md`'s parent directory. Respect `*(manual)*` skills — only load them when explicitly requested.
5. **Keep in sync:** Re-run `python skill_router.py build` after installing or removing skills.

## Category Directory

| Category | Skills | Open ONLY when the task involves... | Category Index File |
| :--- | :---: | :--- | :--- |
| **<Category Title>** | <N> | <Scope / trigger keywords> | `<INDEX_DIR>/categories/<slug>.md` |
