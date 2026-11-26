# LLM Setup Playbook (`skill-router`)

This file is written directly for **any LLM coding agent** (Claude Code, Codex, Antigravity, Cursor, Windsurf, Copilot, Cline, OpenCode, Aider, etc.) asked to set up `skill-router` for a user.

Follow these steps in order. Do **not** skip verification.

---

## Step 1: Ask the user 2 quick preferences (if not already stated)

1. **Scope & mode:**
   - **Index Mode (default, non-destructive):** Scans all existing skill folders without moving files; creates categorized index + tiny router rule.
   - **Vault Mode (maximum token savings):** Moves non-essential skills out of eager auto-load folders into `~/.skill-router/vault/` (reversible with `unpark`), optionally keeping a few `always_eager` skills. Ask which skills (if any) to keep eager before running `park`.
2. **Which LLM tool(s) to wire up:**
   - `claude`, `codex`, `antigravity`, `cursor`, `windsurf`, `copilot`, or `generic`.

---

## Step 2: Scan all installed skills

Run:

```bash
python skill_router.py init
python skill_router.py scan --out ~/.skill-router/scan.json
```

*(If setting up for a single workspace instead of machine-wide, pass `--index-dir ./.skill-router` and `--workspace .` on every command.)*

Inspect `~/.skill-router/scan.json`. It lists every discovered skill's `name`, `source`, `description`, `manual_only`, and `path`.

---

## Step 3: Curate domain-specific categories in `router.config.json`

Read `~/.skill-router/router.config.json` and tailor `categories` + `skill_category_map` so they fit **this user's actual skills**:

- Aim for **6–18 mutually exclusive categories** (ideally 5–60 skills per category).
- Write each category's `description` as crisp trigger criteria ("Open ONLY when the task involves…") so any LLM can route accurately on Stage 1 without opening irrelevant categories.
- Put ambiguous skills into `skill_category_map` (`"skill-name": "category-slug"`) so **zero** skills fall into `general-and-uncategorized` unnecessarily.
- Add any custom project or local skill folders to `"sources"`:
  ```json
  { "name": "team", "path": "/path/to/team/skills", "mode": "flat", "priority": 1 }
  ```
- Keep `"ROUTER.md"` compact (well under 24,000 bytes — typically 2,000–7,000 bytes).

---

## Step 4: (Optional — Vault Mode only) Park eager skills

Only run this if the user opted into Vault Mode to cut eager auto-load tokens:

```bash
# Always preview first
python skill_router.py park --from <eager_skills_dir> --keep <top_skills...> --dry-run

# Execute after user confirms
python skill_router.py park --from <eager_skills_dir> --keep <top_skills...>
```

> **Windows / multi-agent note:** If another agent folder contains symlinks or NTFS junctions pointing into `<eager_skills_dir>`, pass `--clean-mirrors <mirror_dir>` so no dangling links are left behind. Everything moved by `park` is recorded in `vault-manifest.json` and can be restored verbatim with `python skill_router.py unpark`.

---

## Step 5: Build, verify, and benchmark

```bash
python skill_router.py build --config ~/.skill-router/router.config.json
python skill_router.py verify
python skill_router.py bench
```

Confirm all three checks pass:
- `verify` outputs `PASS` (0 missing paths, 0 duplicates, `ROUTER.md` <= 24 KB).
- `bench` confirms 100% of sampled `SKILL.md` files are readable, 0 broken relative links, 0 irrelevant categories opened per lookup, and reports exact token reduction %.

---

## Step 6: Install adapters for the requested LLM(s)

Run once per target LLM the user wants wired up:

```bash
python skill_router.py install --target <claude|codex|antigravity|cursor|windsurf|copilot|generic>
```

- All markdown adapters (`claude`, `codex`, `copilot`, `generic`) use `<!-- skill-router:start -->` / `<!-- skill-router:end -->` delimiters so existing user instructions are never overwritten and updates are idempotent.
- For `antigravity`, a standalone local plugin is written to `~/.gemini/config/plugins/skill-router/` so it loads via the separate rules budget.
- For sandboxed tools that restrict reads outside the workspace, either grant read access to `~/.skill-router` or use a workspace-local `--index-dir ./.skill-router`.

---

## Step 7: Report results to the user

Summarize:
1. Total unique skills indexed and number of categories created.
2. Exact measured token savings from `bench` / `stats` (idle turn & 20-turn session) and end-to-end local lookup time (ms).
3. Which LLM adapter(s) were installed and where.
4. How to refresh after adding new skills:
   ```bash
   python skill_router.py build --config ~/.skill-router/router.config.json
   python skill_router.py install --target <target>
   ```
5. If Vault Mode was used, remind the user that `python skill_router.py unpark` reverses every file move cleanly.
