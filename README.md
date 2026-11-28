# skill-router

Do you have to many skills and it is eating your tokens and slowing down your AI, This will fix it

**Two-stage categorized skill routing for LLM coding agents — cut skill-prompt token overhead by 80–97% without losing access to any skill.**

[![Watch the skill-router launch film in 1080p with sound](docs/preview.webp)](https://codemaster64.github.io/skill-router/)

> **Launch film (44s · 1080p):** [**▶ Watch with Sound (1080p HD Player)**](https://codemaster64.github.io/skill-router/) · [Download `.mp4` (`v1.0.0`)](https://github.com/Codemaster64/skill-router/releases/download/v1.0.0/skill-router-ad.mp4) · [English Subtitles (`.srt`)](docs/subtitles_en.srt) · [Credits](docs/FILM_CREDITS.md) *(voiceover: Chatterbox MIT with speaker reference from Boson AI's Higgs Audio v3)*

When you install 50–400+ agent skills across tools like Claude Code, Codex, Antigravity, Cursor, or Windsurf, flat skill loading injects every skill's name and description into the system prompt on **every single turn**. That burns thousands of input tokens per message, slows down Time-To-First-Token (TTFT), and causes host tools to hit prompt budget caps and silently truncate skills.

`skill-router` fixes this with a **strict two-stage lookup**:

```text
Normal flat loading (every turn):
  System prompt ──▶ [All 300 skill descriptions: ~18,000 tokens every turn]

Two-stage skill-router:
  System prompt ──▶ [Category Directory only: ~900 tokens every turn]
                         │
                         ├─ No domain match? ──▶ 0 files opened (done!)
                         │
                         └─ Domain matches?  ──▶ Open ONLY 1 relevant category file (~800 tokens)
                                                      │
                                                      └─ Load ONLY the matching SKILL.md
```

- **Zero dependencies** — single-file Python 3.9+ standard-library CLI (`skill_router.py`), works on Windows, macOS, and Linux.
- **Generic for any domain** — works for software, CAD, legal, finance, science, creative media, or custom workflows via `router.config.json`.
- **LLM-setup ready** — hand this repo to **any LLM** (Claude Code, Codex, Antigravity, Cursor, Windsurf, Copilot, Cline, OpenCode, Aider) and tell it: *"Follow `LLM_SETUP.md` to set up skill-router for me."*
- **Safe & reversible token-saving Vault mode** — run in read-only **Index Mode** (unifies skills across tools without moving files) or **Vault Mode** (`park` / `unpark`) to move seldom-used skills out of eager auto-load folders while keeping every `SKILL.md`, `scripts/`, and `references/` folder 100% usable.

---

## Quick Start

### Option A: Let your LLM set it up automatically (recommended)
Open this repo in Claude Code, Codex, Antigravity, Cursor, Windsurf, or any other agent and ask:

> Read `LLM_SETUP.md` and set up `skill-router` for my installed skills.

The LLM will scan your skills, design clean domain-specific categories for your exact skill set, build and verify the index, report measured token savings, and wire up the adapter(s) you choose.

### Option B: Manual CLI quickstart

```bash
# 1. Initialize starter config (~/.skill-router/router.config.json)
python skill_router.py init

# 2. Build categorized index from all detected skill locations
python skill_router.py build

# 3. Verify every filepath and benchmark speed & token savings
python skill_router.py verify
python skill_router.py bench

# 4. Install the tiny Category Directory into your LLM(s)
python skill_router.py install --target claude
python skill_router.py install --target codex
python skill_router.py install --target antigravity
# Also supported: cursor, windsurf, copilot, generic
```

---

## Two Modes: Index Mode vs. Vault Mode

| Mode | Moves files? | Best for | Token savings |
| :--- | :---: | :--- | :--- |
| **Index Mode** (`build` + `install`) | No | Unifying skills across Claude/Codex/Antigravity & recovering budget-truncated skills | Prevents wasted search turns & recovers hidden skills |
| **Vault Mode** (`park` + `build` + `install`) | Yes (100% reversible via `unpark`) | Maximum prompt-token & TTFT reduction when you have 30+ eager skills | **80–95% fewer skill-prompt tokens on every turn** |

### Using Vault Mode safely (reversible)

```bash
# Preview first without moving anything (keep your top everyday skills eager!)
python skill_router.py park --from ~/.agents/skills --keep tdd code-review --dry-run

# Move non-eager skills into ~/.skill-router/vault/ (preserves entire skill folders)
python skill_router.py park --from ~/.agents/skills --keep tdd code-review

# Rebuild index and refresh installed LLM adapters
python skill_router.py build
python skill_router.py install --target claude

# Need everything back in its exact original folder? One command:
python skill_router.py unpark
```

> **Break-even note:** Because the Category Directory itself is ~500–1,200 tokens, `skill-router` starts saving net tokens once you have **~15+ skills** (and saves **85–97%** when you have 100–450+ skills). If you only use 5–10 skills total, keeping them eager is already optimal.

> **Why skills keep working in Vault Mode:** `park` moves the entire skill directory (not just `SKILL.md`), so companion `scripts/`, `references/`, and `resources/` folders stay together. The router rule instructs the LLM to resolve relative paths inside `SKILL.md` against that `SKILL.md`'s parent directory.

---

## CLI Commands

| Command | Purpose |
| :--- | :--- |
| `init` | Create a starter `router.config.json` in `~/.skill-router` (or `--index-dir`). |
| `scan` | Discover all skills across configured & default roots and print/write JSON. |
| `build` | Categorize skills and generate `categories/*.md`, `ROUTER.md`, `README.md`, and `index.manifest.json`. |
| `lookup` | Stage-2 CLI helper: read **only** one category file (`--category <slug>`) and optionally rank by `--query`. |
| `verify` | Assert 0 missing `SKILL.md` paths, 0 duplicates, 0 empty descriptions, and `ROUTER.md <= 24 KB`. |
| `stats` | Estimate flat vs. two-stage token usage (idle turn, 1-category turn, and 20-turn session). |
| `bench` | Measure actual read latency (ms), verify sample `SKILL.md` + relative links, and report token savings. |
| `install` | Wire `ROUTER.md` into `claude`, `codex`, `antigravity`, `cursor`, `windsurf`, `copilot`, or `generic` (idempotent, delimited). |
| `uninstall` | Cleanly remove only the `skill-router` block or generated adapter file. |
| `park` / `unpark` | Reversibly offload eager skills into the vault (and restore them verbatim). |

---

## Supported LLMs & Editors

See [adapters/README.md](adapters/README.md) for exact installation locations and sandbox notes for:
- **Claude Code** (`~/.claude/CLAUDE.md`)
- **OpenAI Codex** (`~/.codex/AGENTS.md`)
- **Google Antigravity** (`~/.gemini/config/plugins/skill-router/`)
- **Cursor** (`.cursor/rules/skill-router.mdc`)
- **Windsurf** (`.windsurf/rules/skill-router.md`)
- **GitHub Copilot** (`.github/copilot-instructions.md`)
- **Cline / OpenCode / Aider / Gemini CLI / Any custom LLM** (`AGENTS.md` or paste `ROUTER.md`)

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
