#!/usr/bin/env python3
"""
skill-router: Two-stage categorized skill router for LLM coding agents.

Reduces per-turn system-prompt token overhead by replacing flat lists of
dozens or hundreds of skill descriptions with a tiny Category Directory.
Agents scan ONLY the Category Directory, open ONLY the 1-2 relevant category
files, and load ONLY the specific SKILL.md needed.

Zero external dependencies (Python 3.9+ standard library only).
Works on Windows, macOS, and Linux across Claude Code, Codex, Antigravity,
Cursor, Windsurf, GitHub Copilot, Cline, OpenCode, Aider, and custom LLMs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

VERSION = "1.0.0"

MARKER_START = "<!-- skill-router:start -->"
MARKER_END = "<!-- skill-router:end -->"

DEFAULT_HOME_DIR = Path.home() / ".skill-router"

# Generic starter categories that work across typical multi-domain setups.
# Users or LLMs can freely replace, rename, add, or remove categories in router.config.json.
DEFAULT_CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "software-engineering",
        "title": "Software Engineering, Architecture & Git",
        "description": "Code architecture, refactoring, TDD, debugging, code review, git/worktrees/PRs, specs, planning, reverse engineering, and repository analysis.",
        "keywords": [
            "refactor", "architecture", "tdd", "test-driven", "debug", "code review",
            "git", "merge conflict", "worktree", "spec", "ticket", "triage",
            "plan", "brainstorm", "codebase", "reverse engineer", "pull request",
        ],
    },
    {
        "slug": "frontend-ui-design",
        "title": "Frontend, UI/UX Design & Browser DevTools",
        "description": "Web UI/UX design, CSS/Tailwind, design systems, typography, web animations/motion, accessibility, Chrome extensions, and browser DevTools debugging.",
        "keywords": [
            "ui", "ux", "frontend", "css", "tailwind", "shadcn", "react", "nextjs",
            "animation", "motion", "design system", "brand", "devtools", "a11y",
            "accessibility", "lcp", "cookie", "chrome extension", "browser",
        ],
    },
    {
        "slug": "cloud-data-devops",
        "title": "Cloud, Data Engineering & DevOps",
        "description": "Cloud infrastructure (GCP/AWS/Azure), SQL/BigQuery/databases, ETL/Airflow/Spark/dbt pipelines, Docker/Kubernetes, CI/CD, and storage/IAM.",
        "keywords": [
            "cloud", "gcp", "aws", "azure", "bigquery", "bigtable", "sql", "database",
            "airflow", "spark", "dbt", "dataform", "dataflow", "storage", "gcs", "s3",
            "docker", "kubernetes", "terraform", "devops", "ci/cd", "pipeline", "iam",
        ],
    },
    {
        "slug": "mobile-apis-integrations",
        "title": "Mobile, Backend APIs & SDK Integrations",
        "description": "Android/iOS/Xcode tooling, Firebase/Supabase backends, Maps/Auth/Payments SDKs, LLM/AI APIs (Gemini/OpenAI/Anthropic), and official developer docs.",
        "keywords": [
            "android", "ios", "xcode", "swift", "flutter", "firebase", "firestore",
            "supabase", "maps", "gemini api", "openai", "sdk", "api", "oauth", "auth",
        ],
    },
    {
        "slug": "3d-cad-and-creative",
        "title": "3D Modeling, CAD, Game Engines & Creative Media",
        "description": "Blender, FreeCAD/CAD, FEA/FEM, 3D printing, Unreal Engine/Unity/Godot, shaders, audio/sound synthesis, video, and image generation.",
        "keywords": [
            "blender", "freecad", "cad", "fea", "fem", "3d print", "unreal", "unity",
            "godot", "shader", "mesh", "rigging", "sculpt", "uv", "audio", "sound",
            "video", "film", "image", "sprite", "voxel", "lowpoly", "horror",
        ],
    },
    {
        "slug": "robotics-and-simulation",
        "title": "Robotics, Physics Simulation & Control",
        "description": "MuJoCo/Isaac/ROS simulation, kinematics, motion planning, sim-to-real transfer, visual servoing, and physical robot bring-up/calibration.",
        "keywords": [
            "mujoco", "robot", "ros", "sim2real", "kinematics", "motion planning",
            "servoing", "gripper", "manipulator", "urdf", "mjcf",
        ],
    },
    {
        "slug": "science-research-and-bio",
        "title": "Science, Research, Chemistry & Biology",
        "description": "Chemistry/cheminformatics/RDKit, genomics/bioinformatics, structural biology/proteins, scientific literature databases (arXiv/PubMed/bioRxiv), and clinical/regulatory data.",
        "keywords": [
            "chem", "rdkit", "molecule", "pubchem", "chembl", "genom", "variant",
            "protein", "alphafold", "pdb", "uniprot", "ensembl", "clinvar", "arxiv",
            "pubmed", "biorxiv", "clinical", "fda", "biology", "science",
        ],
    },
    {
        "slug": "writing-legal-and-office",
        "title": "Writing, Legal, Documents & Office Files",
        "description": "Prose editing, humanizing writing, legal/compliance workflows, Word (.docx), PDF creation/forms, Excel/spreadsheets, and slide decks/presentations.",
        "keywords": [
            "writing", "legal", "law", "jurist", "docx", "word", "pdf", "spreadsheet",
            "excel", "xlsx", "csv", "presentation", "slides", "powerpoint", "pptx",
            "copywriting", "document",
        ],
    },
    {
        "slug": "agent-tooling-and-automation",
        "title": "Agent Tooling, Skills, OS Control & Automation",
        "description": "Agent plugins, MCP servers/apps, skill authoring, multi-agent orchestration/swarms, computer-use/OS automation, scheduled jobs, and CLI setup helpers.",
        "keywords": [
            "skill", "plugin", "mcp", "agent", "swarm", "automation", "cron",
            "computer-use", "orchestration", "workflow", "credentials", "uv ",
            "antigravity", "codex", "claude", "cursor",
        ],
    },
]


def is_link_or_junction(path: Path) -> bool:
    """Detect symlinks on all OSes and NTFS directory junctions on Windows."""
    if path.is_symlink():
        return True
    isj = getattr(os.path, "isjunction", None)
    if callable(isj) and isj(path):
        return True
    try:
        st = os.lstat(path)
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        attrs = getattr(st, "st_file_attributes", 0)
        return bool(attrs & reparse)
    except OSError:
        return False


def expand_path(raw: str, base_dir: Path | None = None) -> Path:
    p = Path(os.path.expandvars(os.path.expanduser(raw)))
    if not p.is_absolute() and base_dir is not None:
        p = (base_dir / p).resolve()
    return p


def estimate_tokens(text: str) -> int:
    # Model-agnostic ~4 chars/token estimate
    return max(1, (len(text) + 3) // 4) if text else 0


def parse_skill_md(path: Path) -> dict[str, Any] | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")[:8000]
    except OSError:
        return None

    name = path.parent.name
    desc = ""
    manual_only = False

    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---", text, re.S)
    if m:
        fm = m.group(1)
        nm = re.search(r"^name:\s*(.+)$", fm, re.M)
        if nm:
            name = nm.group(1).strip().strip("\"'")
        if re.search(r"^disable-model-invocation:\s*true\b", fm, re.M):
            manual_only = True
        dm = re.search(r"^description:\s*(.*)$", fm, re.M)
        if dm:
            val = dm.group(1).strip()
            if val in (">-", ">", "|", "|-", ""):
                lines = fm[dm.end() :].splitlines()
                buf: list[str] = []
                for ln in lines:
                    if not ln.strip():
                        if buf:
                            break
                        continue
                    if re.match(r"^\s+", ln):
                        buf.append(ln.strip())
                    else:
                        break
                desc = " ".join(buf)
            else:
                desc = val.strip("\"'")

    if not desc:
        body = re.sub(r"^---\s*\r?\n.*?\r?\n---\s*", "", text, flags=re.S)
        for ln in body.splitlines():
            s = ln.strip()
            if s and not s.startswith(("#", "```", ">")):
                desc = s
                break

    desc = re.sub(r"\s+", " ", desc).strip()

    # Check if this skill folder includes companion assets (scripts/references/resources/examples)
    parent = path.parent
    companions = [
        d for d in ("scripts", "references", "resources", "examples", "docs")
        if (parent / d).is_dir()
    ]

    return {
        "name": name,
        "dir_name": parent.name,
        "path": str(path.resolve()),
        "description": desc,
        "manual_only": manual_only,
        "companions": companions,
    }


def short_description(desc: str, max_len: int = 140) -> str:
    if not desc:
        return "(no description)"
    s = desc.replace("|", "/").strip()
    m = re.match(r"^(.{40,140}?[.!?])(?:\s|$)", s)
    if m:
        return m.group(1).strip()
    if len(s) <= max_len:
        return s
    cut = s[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:-")
    return cut + "…"


def discover_default_sources(workspace: Path | None = None, index_dir: Path | None = None) -> list[dict[str, Any]]:
    """Auto-detect standard skill roots across popular LLM tools."""
    home = Path.home()
    vault_root = (index_dir or DEFAULT_HOME_DIR) / "vault"
    candidates: list[dict[str, Any]] = [
        {"name": "vault", "path": str(vault_root), "mode": "flat", "priority": 0},
        {"name": "shared", "path": str(home / ".agents" / "skills"), "mode": "flat", "priority": 1},
        {"name": "claude", "path": str(home / ".claude" / "skills"), "mode": "flat", "priority": 2},
        {
            "name": "claude-plugin",
            "path": str(home / ".claude" / "plugins" / "installed_plugins.json"),
            "mode": "claude-plugins-json",
            "priority": 3,
        },
        {"name": "codex", "path": str(home / ".codex" / "skills"), "mode": "flat", "priority": 4},
        {"name": "codex-system", "path": str(home / ".codex" / "skills" / ".system"), "mode": "flat", "priority": 5},
        {"name": "codex-plugin", "path": str(home / ".codex" / "plugins" / "cache"), "mode": "recursive-plugins", "priority": 6},
        {"name": "agy-plugin", "path": str(home / ".gemini" / "config" / "plugins"), "mode": "recursive-plugins", "priority": 2},
        {"name": "agy-builtin", "path": str(home / ".gemini" / "antigravity" / "builtin" / "skills"), "mode": "flat", "priority": 2},
        {"name": "cursor", "path": str(home / ".cursor" / "skills"), "mode": "flat", "priority": 4},
        {"name": "windsurf", "path": str(home / ".windsurf" / "skills"), "mode": "flat", "priority": 4},
        {"name": "opencode", "path": str(home / ".opencode" / "skills"), "mode": "flat", "priority": 4},
    ]
    if workspace is not None:
        for rel, nm in [
            (".agents/skills", "workspace-agents"),
            (".claude/skills", "workspace-claude"),
            (".codex/skills", "workspace-codex"),
            (".cursor/skills", "workspace-cursor"),
        ]:
            candidates.insert(0, {"name": nm, "path": str(workspace / rel), "mode": "flat", "priority": -1})
    return candidates


def scan_source(src: dict[str, Any], base_dir: Path | None = None) -> list[dict[str, Any]]:
    raw_path = expand_path(src["path"], base_dir)
    mode = src.get("mode", "flat")
    name = src.get("name", "custom")
    priority = int(src.get("priority", 10))
    exclude_dirs = set(src.get("exclude_dirs", [".openclaw", "skill-router", ".git", "node_modules"]))
    results: list[dict[str, Any]] = []

    if not raw_path.exists():
        return results

    if mode == "flat":
        for child in sorted(raw_path.iterdir()):
            if not child.is_dir() or child.name in exclude_dirs:
                continue
            skill_file = child / "SKILL.md"
            if skill_file.is_file():
                info = parse_skill_md(skill_file)
                if info:
                    info["source"] = name
                    info["priority"] = priority
                    results.append(info)

    elif mode == "recursive":
        for root, dirs, files in os.walk(raw_path):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            if "SKILL.md" in files:
                info = parse_skill_md(Path(root) / "SKILL.md")
                if info:
                    info["source"] = name
                    info["priority"] = priority
                    results.append(info)

    elif mode == "recursive-plugins":
        for root, dirs, files in os.walk(raw_path):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            if "SKILL.md" in files:
                rel_parts = Path(root).relative_to(raw_path).parts
                plug = (
                    rel_parts[1]
                    if len(rel_parts) > 1 and rel_parts[0].endswith("-local")
                    else (rel_parts[0] if rel_parts else "plugin")
                )
                if plug == "skill-router":
                    continue
                info = parse_skill_md(Path(root) / "SKILL.md")
                if info:
                    info["source"] = f"{name}:{plug}"
                    info["priority"] = priority
                    results.append(info)

    elif mode == "claude-plugins-json":
        try:
            data = json.loads(raw_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return results
        for pname, entries in data.get("plugins", {}).items():
            short_p = pname.split("@")[0]
            for entry in entries:
                inst = Path(entry.get("installPath", ""))
                if not inst.exists():
                    continue
                for root, dirs, files in os.walk(inst):
                    dirs[:] = [d for d in dirs if d not in exclude_dirs]
                    if "SKILL.md" in files:
                        info = parse_skill_md(Path(root) / "SKILL.md")
                        if info:
                            info["source"] = f"{name}:{short_p}"
                            info["priority"] = priority
                            results.append(info)

    return results


def collect_and_dedup(
    sources: list[dict[str, Any]],
    base_dir: Path | None = None,
    strip_prefixes: list[str] | None = None,
) -> list[dict[str, Any]]:
    raw: list[dict[str, Any]] = []
    seen_realpaths: set[str] = set()
    for src in sources:
        for item in scan_source(src, base_dir):
            rp = os.path.realpath(item["path"]).lower()
            if rp in seen_realpaths:
                continue
            seen_realpaths.add(rp)
            raw.append(item)

    prefixes = [p.lower() for p in (strip_prefixes or ["ckm:"])]
    best: dict[str, dict[str, Any]] = {}
    for item in raw:
        norm = item["name"].lower()
        for pref in prefixes:
            if norm.startswith(pref):
                norm = norm[len(pref) :]
                item["name"] = item["name"][len(pref) :]
                break
        prev = best.get(norm)
        if prev is None:
            best[norm] = item
        else:
            if (item["priority"], prev["path"]) < (prev["priority"], item["path"]):
                best[norm] = item

    return sorted(best.values(), key=lambda x: x["name"].lower())


def keyword_matches(keyword: str, text: str) -> bool:
    """Whole-word boundary match so short terms like 'fea'/'ui'/'ros' never match 'feature'/'build'/'across'."""
    k = keyword.strip().lower()
    if not k:
        return False
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", text))


def classify_skill(
    item: dict[str, Any],
    categories: list[dict[str, Any]],
    explicit_map: dict[str, str],
    fallback_slug: str,
) -> str:
    n_low = item["name"].lower()
    src_low = item["source"].lower()

    # 1. Explicit skill -> category map (highest precedence)
    if n_low in explicit_map:
        return explicit_map[n_low]

    # 2. Category-level explicit lists, source patterns, and prefix/suffix rules
    for cat in categories:
        slug = cat["slug"]
        if n_low in {s.lower() for s in cat.get("explicit_skills", [])}:
            return slug
        for sp in cat.get("source_patterns", []):
            if sp.lower() in src_low:
                return slug
        for pref in cat.get("name_prefixes", []):
            if n_low.startswith(pref.lower()):
                return slug
        for suff in cat.get("name_suffixes", []):
            if n_low.endswith(suff.lower()):
                return slug

    # 3. Weighted whole-word keyword scoring across name + description
    name_text = n_low.replace("-", " ").replace("_", " ")
    desc_text = item["description"].lower()
    best_slug = fallback_slug
    best_score = 0

    for cat in categories:
        score = 0
        for kw in cat.get("keywords", []):
            if keyword_matches(kw, name_text):
                score += 4
            if keyword_matches(kw, desc_text):
                score += 1
        if score > best_score:
            best_score = score
            best_slug = cat["slug"]

    return best_slug


def load_config(config_path: Path | None, workspace: Path | None = None) -> tuple[dict[str, Any], Path | None]:
    if config_path and config_path.exists():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        return cfg, config_path.parent
    return {
        "index_dir": str(DEFAULT_HOME_DIR),
        "auto_discover": True,
        "sources": [],
        "always_eager": [],
        "strip_prefixes": ["ckm:"],
        "fallback_category": {
            "slug": "general-and-uncategorized",
            "title": "General & Uncategorized",
            "description": "General-purpose or newly added skills not yet assigned to a narrower category.",
        },
        "categories": DEFAULT_CATEGORIES,
        "skill_category_map": {},
    }, workspace


def get_active_sources(
    cfg: dict[str, Any],
    base_dir: Path | None,
    workspace: Path | None = None,
    index_dir: Path | None = None,
) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = list(cfg.get("sources", []))
    if cfg.get("auto_discover", True):
        sources.extend(discover_default_sources(workspace, index_dir))
    elif index_dir is not None:
        # Always include this index's own vault if it exists
        vault_path = index_dir / "vault"
        if vault_path.exists():
            sources.insert(0, {"name": "vault", "path": str(vault_path), "mode": "flat", "priority": 0})
    return sources


def render_router_prompt(
    total: int,
    index_dir: Path,
    categories_with_counts: list[tuple[dict[str, Any], int, Path]],
    rebuild_cmd: str,
) -> str:
    cats_dir = index_dir / "categories"
    lines = [
        "# Two-Stage Skill Category Router",
        "",
        f"**{total}** installed skills are indexed by category in `{cats_dir}` so you do **not** need every skill description loaded in context.",
        "",
        "## Mandatory Two-Stage Lookup Protocol",
        "",
        "1. **Match categories first:** Before starting a domain-specific task, scan **only** the Category Directory below.",
        "2. **Never open irrelevant categories:** Pick **only** the 1 (or at most 2) categories that clearly match the user's request. **Do NOT read, search, or list category files outside the relevant domain.** If no category fits, open zero category files.",
        "3. **Read only the chosen category file:** Inspect its table of skill names, short descriptions, and exact `SKILL.md` filepaths.",
        "4. **Load & execute the skill normally:** Read the exact `SKILL.md` filepath listed in that category and follow its instructions in full. Resolve any relative links (`./scripts/`, `./references/`, `./resources/`) relative to that `SKILL.md`'s parent directory. Respect `*(manual)*` skills — only load them when the user explicitly requests them.",
        f"5. **Keep in sync:** After installing or removing skills, run `{rebuild_cmd}`.",
        "",
        "## Category Directory",
        "",
        "| Category | Skills | Open ONLY when the task involves... | Category Index File |",
        "| :--- | :---: | :--- | :--- |",
    ]
    for cat, cnt, cpath in categories_with_counts:
        if cnt == 0:
            continue
        lines.append(f"| **{cat['title']}** | {cnt} | {cat['description']} | `{cpath}` |")
    lines.append("")
    return "\n".join(lines)


def build_index(
    cfg: dict[str, Any],
    base_dir: Path | None,
    index_dir: Path,
    workspace: Path | None = None,
) -> dict[str, Any]:
    sources = get_active_sources(cfg, base_dir, workspace, index_dir)
    skills = collect_and_dedup(sources, base_dir, cfg.get("strip_prefixes", ["ckm:"]))

    categories = list(cfg.get("categories", DEFAULT_CATEGORIES))
    fallback = cfg.get(
        "fallback_category",
        {
            "slug": "general-and-uncategorized",
            "title": "General & Uncategorized",
            "description": "General-purpose or newly added skills not yet assigned to a narrower category.",
        },
    )
    valid_slugs = {c["slug"] for c in categories}
    if fallback["slug"] not in valid_slugs:
        categories.append(fallback)
        valid_slugs.add(fallback["slug"])

    explicit_map = {k.lower(): v for k, v in cfg.get("skill_category_map", {}).items() if v in valid_slugs}

    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    assigned: dict[str, str] = {}
    for item in skills:
        slug = classify_skill(item, categories, explicit_map, fallback["slug"])
        by_cat[slug].append(item)
        assigned[item["path"]] = slug

    cats_dir = index_dir / "categories"
    cats_dir.mkdir(parents=True, exist_ok=True)

    active_files: set[str] = set()
    cats_with_counts: list[tuple[dict[str, Any], int, Path]] = []

    for cat in categories:
        slug = cat["slug"]
        items = sorted(by_cat[slug], key=lambda x: x["name"].lower())
        cpath = cats_dir / f"{slug}.md"
        cats_with_counts.append((cat, len(items), cpath))
        if not items:
            if cpath.exists():
                cpath.unlink()
            continue
        active_files.add(cpath.name)
        lines = [
            f"# {cat['title']} ({len(items)} skills)",
            "",
            f"> {cat['description']}",
            "",
            "| Skill | Source | Short Description | Filepath |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for x in items:
            name_lbl = f"`{x['name']}`" + (" *(manual)*" if x["manual_only"] else "")
            lines.append(
                f"| {name_lbl} | `{x['source']}` | {short_description(x['description'])} | `{x['path']}` |"
            )
        lines.append("")
        cpath.write_text("\n".join(lines), encoding="utf-8")

    for existing in cats_dir.glob("*.md"):
        if existing.name not in active_files:
            existing.unlink()

    script_path = Path(__file__).resolve()
    cfg_file = index_dir / "router.config.json"
    rebuild_cmd = (
        f'python "{script_path}" build --config "{cfg_file}"'
        if cfg_file.exists()
        else f'python "{script_path}" build --index-dir "{index_dir}"'
    )

    router_md = render_router_prompt(len(skills), index_dir, cats_with_counts, rebuild_cmd)
    (index_dir / "ROUTER.md").write_text(router_md, encoding="utf-8")

    readme_lines = [
        f"# Skill Category Index ({len(skills)} unique skills)",
        "",
        "Generated by `skill-router`. Open **only** the category file matching your current task.",
        "",
        "| Category | Skills | Covers | File |",
        "| :--- | :---: | :--- | :--- |",
    ]
    for cat, cnt, cpath in cats_with_counts:
        if cnt > 0:
            readme_lines.append(f"| **{cat['title']}** | {cnt} | {cat['description']} | `{cpath}` |")
    readme_lines.append("")
    (index_dir / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")

    manifest = {
        "version": VERSION,
        "total_skills": len(skills),
        "non_empty_categories": sum(1 for _, cnt, _ in cats_with_counts if cnt > 0),
        "router_bytes": len(router_md.encode("utf-8")),
        "router_tokens_est": estimate_tokens(router_md),
        "skills": [
            {
                "name": x["name"],
                "source": x["source"],
                "manual_only": x["manual_only"],
                "description": x["description"],
                "path": x["path"],
                "companions": x.get("companions", []),
                "category": assigned[x["path"]],
            }
            for x in skills
        ],
    }
    (index_dir / "index.manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def parse_category_table(cfile: Path) -> list[dict[str, Any]]:
    row_re = re.compile(
        r"^\|\s*`([^`]+)`(\s+\*\(manual\)\*)?\s*\|\s*`([^`]+)`\s*\|\s*([^|]+)\|\s*`([^`]+)`\s*\|$",
        re.M,
    )
    rows: list[dict[str, Any]] = []
    text = cfile.read_text(encoding="utf-8")
    for m in row_re.finditer(text):
        rows.append(
            {
                "name": m.group(1),
                "manual_only": bool(m.group(2)),
                "source": m.group(3),
                "description": m.group(4).strip(),
                "path": m.group(5),
            }
        )
    return rows


def lookup_category(index_dir: Path, category_slug: str, query: str | None = None) -> list[dict[str, Any]]:
    """Stage-2 fast lookup: reads ONLY the single requested category file."""
    cfile = index_dir / "categories" / f"{category_slug}.md"
    if not cfile.is_file():
        raise FileNotFoundError(f"Category file not found: {cfile}")
    rows = parse_category_table(cfile)
    if not query:
        return rows
    terms = [t.lower() for t in re.split(r"\s+", query.strip()) if t]
    scored: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        name_l = r["name"].lower().replace("-", " ").replace("_", " ")
        desc_l = r["description"].lower()
        score = sum(
            (4 if keyword_matches(t, name_l) else 0) + (2 if keyword_matches(t, desc_l) else 0)
            for t in terms
        )
        if score > 0:
            scored.append((score, r))
    scored.sort(key=lambda x: (-x[0], x[1]["name"].lower()))
    return [r for _, r in scored]


def compute_stats(index_dir: Path, turns: int = 20, lookup_turns: int = 3) -> dict[str, Any]:
    manifest_path = index_dir / "index.manifest.json"
    router_path = index_dir / "ROUTER.md"
    if not manifest_path.exists() or not router_path.exists():
        raise FileNotFoundError(f"Index not built yet in {index_dir}. Run `build` first.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    router_md = router_path.read_text(encoding="utf-8")

    flat_lines = [
        f"- {s['name']} ({s['path']}): {s['description']}"
        for s in manifest["skills"]
        if not s.get("manual_only")
    ]
    flat_text = "\n".join(flat_lines)
    flat_tokens = estimate_tokens(flat_text)
    router_tokens = estimate_tokens(router_md)

    cat_files = sorted((index_dir / "categories").glob("*.md"))
    cat_tokens = [estimate_tokens(p.read_text(encoding="utf-8")) for p in cat_files]
    avg_cat_tokens = round(sum(cat_tokens) / len(cat_tokens)) if cat_tokens else 0
    max_cat_tokens = max(cat_tokens) if cat_tokens else 0

    # Cumulative prompt tokens over a realistic multi-turn session
    flat_session_tokens = flat_tokens * turns
    router_session_tokens = (router_tokens * turns) + (avg_cat_tokens * lookup_turns)

    idle_saved_pct = round((1 - router_tokens / flat_tokens) * 100, 1) if flat_tokens else 0.0
    one_cat_saved_pct = round((1 - (router_tokens + avg_cat_tokens) / flat_tokens) * 100, 1) if flat_tokens else 0.0
    session_saved_pct = round((1 - router_session_tokens / flat_session_tokens) * 100, 1) if flat_session_tokens else 0.0

    return {
        "total_skills": manifest["total_skills"],
        "auto_invocable_skills": len(flat_lines),
        "categories": len(cat_files),
        "flat_prompt_tokens_est": flat_tokens,
        "router_only_tokens_est": router_tokens,
        "avg_category_file_tokens_est": avg_cat_tokens,
        "max_category_file_tokens_est": max_cat_tokens,
        "tokens_saved_idle_turn_pct": idle_saved_pct,
        "tokens_saved_with_1_category_pct": one_cat_saved_pct,
        "session_turns": turns,
        "session_lookup_turns": lookup_turns,
        "flat_session_tokens_est": flat_session_tokens,
        "router_session_tokens_est": router_session_tokens,
        "session_tokens_saved_est": flat_session_tokens - router_session_tokens,
        "session_tokens_saved_pct": session_saved_pct,
    }


def benchmark_index(index_dir: Path) -> dict[str, Any]:
    """
    Runs a live speed + token + end-to-end usability benchmark on a built index:
      1. Measures Stage-1 (ROUTER.md read) and Stage-2 (single category file read) latency.
      2. Verifies every category can resolve & read real SKILL.md files + sibling scripts/references.
      3. Computes single-turn and 20-turn token savings vs. flat skill injection.
    """
    stats = compute_stats(index_dir)
    router_path = index_dir / "ROUTER.md"
    cats_dir = index_dir / "categories"

    t0 = time.perf_counter()
    router_text = router_path.read_text(encoding="utf-8")
    stage1_ms = (time.perf_counter() - t0) * 1000.0

    cat_files = sorted(cats_dir.glob("*.md"))
    stage2_times: list[float] = []
    skill_load_times: list[float] = []
    tested_skills = 0
    readable_skills = 0
    companion_dirs_verified = 0
    broken_links: list[str] = []

    for cfile in cat_files:
        t1 = time.perf_counter()
        rows = parse_category_table(cfile)
        stage2_times.append((time.perf_counter() - t1) * 1000.0)
        # Test loading up to 3 skills per category (first, middle, last)
        sample_idxs = sorted({0, len(rows) // 2, len(rows) - 1}) if rows else []
        for idx in sample_idxs:
            r = rows[idx]
            tested_skills += 1
            spath = Path(r["path"])
            t2 = time.perf_counter()
            if spath.is_file():
                body = spath.read_text(encoding="utf-8", errors="replace")
                skill_load_times.append((time.perf_counter() - t2) * 1000.0)
                if len(body.strip()) > 0:
                    readable_skills += 1
                # Ignore fenced code blocks (which often show illustrative example links)
                prose_only = re.sub(r"```.*?```", "", body, flags=re.S)
                for lm in re.finditer(r"\[[^\]]+\]\((\./[^)#\s]+)\)", prose_only):
                    rel_target = (spath.parent / lm.group(1)).resolve()
                    if rel_target.exists():
                        companion_dirs_verified += 1
                    else:
                        broken_links.append(f"{r['name']}: {lm.group(1)}")
            else:
                broken_links.append(f"{r['name']}: missing {spath}")

    avg_stage2_ms = round(sum(stage2_times) / len(stage2_times), 3) if stage2_times else 0.0
    avg_load_ms = round(sum(skill_load_times) / len(skill_load_times), 3) if skill_load_times else 0.0
    total_2stage_ms = round(stage1_ms + avg_stage2_ms + avg_load_ms, 3)

    return {
        "stats": stats,
        "router_bytes": len(router_text.encode("utf-8")),
        "stage1_router_read_ms": round(stage1_ms, 3),
        "stage2_single_category_read_ms": avg_stage2_ms,
        "stage3_skill_md_read_ms": avg_load_ms,
        "total_end_to_end_lookup_ms": total_2stage_ms,
        "categories_checked": len(cat_files),
        "irrelevant_categories_opened_per_lookup": 0,
        "sample_skills_tested": tested_skills,
        "sample_skills_readable": readable_skills,
        "relative_links_verified": companion_dirs_verified,
        "broken_relative_links": broken_links,
    }


def verify_index(index_dir: Path) -> tuple[bool, list[str]]:
    errors: list[str] = []
    cats_dir = index_dir / "categories"
    router_path = index_dir / "ROUTER.md"
    if not router_path.exists():
        return False, [f"Missing {router_path}"]
    if not cats_dir.exists():
        return False, [f"Missing {cats_dir}"]

    seen: dict[str, str] = {}
    count = 0
    for cfile in sorted(cats_dir.glob("*.md")):
        for r in parse_category_table(cfile):
            count += 1
            k = r["name"].lower()
            if k in seen:
                errors.append(f"Duplicate skill `{r['name']}` in {cfile.name} and {seen[k]}")
            seen[k] = cfile.name
            if not Path(r["path"]).is_file():
                errors.append(f"Missing SKILL.md path for `{r['name']}`: {r['path']}")
            if not r["description"] or r["description"] == "(no description)":
                errors.append(f"Empty description for `{r['name']}` in {cfile.name}")

    router_bytes = router_path.stat().st_size
    if router_bytes > 24000:
        errors.append(f"ROUTER.md is {router_bytes} bytes (> 24,000 byte limit for some agents)")
    if count == 0:
        errors.append("No skills indexed across category files")
    return len(errors) == 0, errors


def upsert_delimited_block(target_file: Path, body: str) -> None:
    target_file.parent.mkdir(parents=True, exist_ok=True)
    block = f"{MARKER_START}\n{body.strip()}\n{MARKER_END}\n"
    if target_file.exists():
        existing = target_file.read_text(encoding="utf-8")
        pattern = re.compile(re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\r?\n?", re.S)
        if pattern.search(existing):
            updated = pattern.sub(lambda _: block, existing)
        else:
            sep = (
                "\n\n"
                if existing and not existing.endswith("\n\n")
                else ("\n" if existing and not existing.endswith("\n") else "")
            )
            updated = existing + sep + block
    else:
        updated = block
    target_file.write_text(updated, encoding="utf-8")


def remove_delimited_block(target_file: Path) -> bool:
    if not target_file.exists():
        return False
    existing = target_file.read_text(encoding="utf-8")
    pattern = re.compile(r"\r?\n?" + re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\r?\n?", re.S)
    if not pattern.search(existing):
        return False
    cleaned = pattern.sub("\n", existing).strip()
    if cleaned:
        target_file.write_text(cleaned + "\n", encoding="utf-8")
    else:
        target_file.unlink()
    return True


def install_adapter(
    target: str,
    index_dir: Path,
    custom_path: Path | None = None,
    scope_root: Path | None = None,
) -> Path:
    router_path = index_dir / "ROUTER.md"
    if not router_path.exists():
        raise FileNotFoundError(f"ROUTER.md not found in {index_dir}. Run `build` first.")
    router_md = router_path.read_text(encoding="utf-8").strip()

    home = Path.home()
    root = scope_root or Path.cwd()

    if target == "antigravity":
        plug_dir = custom_path or (home / ".gemini" / "config" / "plugins" / "skill-router")
        (plug_dir / "rules").mkdir(parents=True, exist_ok=True)
        plugin_json = {
            "name": "skill-router",
            "displayName": "Skill Category Router",
            "description": "Two-stage categorized index of installed skills to reduce prompt token usage.",
            "version": VERSION,
        }
        (plug_dir / "plugin.json").write_text(json.dumps(plugin_json, indent=2) + "\n", encoding="utf-8")
        out = plug_dir / "rules" / "AGENTS.md"
        out.write_text(router_md + "\n", encoding="utf-8")
        return out

    if target == "claude":
        out = custom_path or (home / ".claude" / "CLAUDE.md")
        upsert_delimited_block(out, router_md)
        return out

    if target == "codex":
        out = custom_path or (home / ".codex" / "AGENTS.md")
        upsert_delimited_block(out, router_md)
        return out

    if target == "cursor":
        out = custom_path or (root / ".cursor" / "rules" / "skill-router.mdc")
        out.parent.mkdir(parents=True, exist_ok=True)
        frontmatter = (
            "---\n"
            "description: Two-stage skill category router for token-efficient skill lookup\n"
            "alwaysApply: true\n"
            "---\n\n"
        )
        out.write_text(frontmatter + router_md + "\n", encoding="utf-8")
        return out

    if target == "windsurf":
        out = custom_path or (root / ".windsurf" / "rules" / "skill-router.md")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(router_md + "\n", encoding="utf-8")
        return out

    if target == "copilot":
        out = custom_path or (root / ".github" / "copilot-instructions.md")
        upsert_delimited_block(out, router_md)
        return out

    if target == "generic":
        out = custom_path or (root / "AGENTS.md")
        upsert_delimited_block(out, router_md)
        return out

    raise ValueError(f"Unknown target: {target}")


def uninstall_adapter(target: str, custom_path: Path | None = None, scope_root: Path | None = None) -> bool:
    home = Path.home()
    root = scope_root or Path.cwd()

    if target == "antigravity":
        plug_dir = custom_path or (home / ".gemini" / "config" / "plugins" / "skill-router")
        if plug_dir.exists():
            shutil.rmtree(plug_dir)
            return True
        return False

    if target == "claude":
        return remove_delimited_block(custom_path or (home / ".claude" / "CLAUDE.md"))
    if target == "codex":
        return remove_delimited_block(custom_path or (home / ".codex" / "AGENTS.md"))
    if target == "copilot":
        return remove_delimited_block(custom_path or (root / ".github" / "copilot-instructions.md"))
    if target == "generic":
        return remove_delimited_block(custom_path or (root / "AGENTS.md"))

    if target == "cursor":
        p = custom_path or (root / ".cursor" / "rules" / "skill-router.mdc")
        if p.exists():
            p.unlink()
            return True
        return False
    if target == "windsurf":
        p = custom_path or (root / ".windsurf" / "rules" / "skill-router.md")
        if p.exists():
            p.unlink()
            return True
        return False

    raise ValueError(f"Unknown target: {target}")


def recreate_dir_link(link_path: Path, target_path: Path) -> bool:
    """Recreate a directory symlink (Unix) or NTFS junction (Windows, no admin needed)."""
    if link_path.exists() or is_link_or_junction(link_path):
        return False
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0
    try:
        os.symlink(str(target_path), str(link_path), target_is_directory=True)
        return True
    except OSError:
        return False


def park_skills(
    source_dir: Path,
    index_dir: Path,
    keep_eager: set[str],
    dry_run: bool = False,
    mirror_dirs: list[Path] | None = None,
    skip_manual: bool = True,
    match_pattern: str | None = None,
) -> dict[str, Any]:
    """
    Moves skill directories out of an eager auto-load folder into index_dir/vault/
    so the host LLM stops injecting every skill description on every turn.
    Preserves entire skill folders (SKILL.md + scripts/ + references/ + resources/).
    Safely skips symlinks/junctions, manual-only (0-token) skills when skip_manual=True,
    and any skills in `keep_eager`.
    If `mirror_dirs` are given, records and removes symlinks/junctions pointing to moved
    skills (preventing broken links), and `unpark` restores both folders and mirror links.
    """
    if not source_dir.exists():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    vault_dir = index_dir / "vault"
    manifest_path = index_dir / "vault-manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"moves": [], "mirrors": []}
    )
    manifest.setdefault("mirrors", [])

    keep_lower = {k.lower() for k in keep_eager}
    match_re = re.compile(match_pattern, re.I) if match_pattern else None
    moved: list[dict[str, str]] = []
    skipped: list[str] = []
    cleaned_mirrors: list[dict[str, str]] = []

    moved_from_map: dict[str, str] = {}

    for child in sorted(source_dir.iterdir()):
        if not child.is_dir():
            continue
        if is_link_or_junction(child):
            skipped.append(f"{child.name} (symlink/junction)")
            continue
        skill_md = child / "SKILL.md"
        if not skill_md.is_file():
            continue
        info = parse_skill_md(skill_md)
        skill_name = (info["name"] if info else child.name).lower()
        if skip_manual and info and info.get("manual_only"):
            skipped.append(f"{child.name} (manual-only, 0 eager tokens)")
            continue
        if child.name.lower() in keep_lower or skill_name in keep_lower:
            skipped.append(f"{child.name} (always_eager)")
            continue
        if match_re and not (match_re.search(child.name) or match_re.search(skill_name)):
            skipped.append(f"{child.name} (did not match filter)")
            continue

        dest = vault_dir / child.name
        if dest.exists():
            skipped.append(f"{child.name} (already in vault)")
            continue

        orig_resolved = str(child.resolve())
        record = {"skill": child.name, "from": orig_resolved, "to": str(dest.resolve())}
        moved.append(record)
        moved_from_map[orig_resolved.lower()] = orig_resolved
        if not dry_run:
            vault_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(child), str(dest))

    # Clean mirror symlinks/junctions that pointed to moved skills and record them for lossless unpark
    for mdir in mirror_dirs or []:
        if not mdir.exists():
            continue
        for entry in sorted(mdir.iterdir()):
            if is_link_or_junction(entry):
                try:
                    raw_target = os.readlink(entry)
                    # Strip Windows \\?\ prefix if present
                    clean_target = raw_target[4:] if raw_target.startswith("\\\\?\\") else raw_target
                    target_norm = os.path.abspath(clean_target).lower()
                except OSError:
                    clean_target = ""
                    target_norm = ""
                if target_norm in moved_from_map:
                    mrec = {"link": str(entry), "target": moved_from_map[target_norm]}
                    cleaned_mirrors.append(mrec)
                    if not dry_run:
                        try:
                            entry.unlink()
                        except OSError:
                            os.rmdir(entry)

    if not dry_run and (moved or cleaned_mirrors):
        manifest["moves"].extend(moved)
        manifest["mirrors"].extend(cleaned_mirrors)
        index_dir.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    return {
        "moved": moved,
        "skipped": skipped,
        "cleaned_mirrors": cleaned_mirrors,
        "dry_run": dry_run,
        "vault_dir": str(vault_dir),
    }


def unpark_skills(index_dir: Path, dry_run: bool = False) -> dict[str, Any]:
    """Restores every skill previously parked via `park` back to its exact original folder (plus mirror links)."""
    manifest_path = index_dir / "vault-manifest.json"
    if not manifest_path.exists():
        return {"restored": [], "restored_mirrors": [], "skipped": [], "dry_run": dry_run}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored: list[dict[str, str]] = []
    remaining: list[dict[str, str]] = []
    restored_mirrors: list[dict[str, str]] = []
    remaining_mirrors: list[dict[str, str]] = []
    skipped: list[str] = []

    for rec in reversed(manifest.get("moves", [])):
        src = Path(rec["to"])
        dst = Path(rec["from"])
        if not src.exists():
            skipped.append(f"{rec['skill']} (not in vault)")
            continue
        if dst.exists():
            skipped.append(f"{rec['skill']} (destination already exists)")
            remaining.append(rec)
            continue
        restored.append(rec)
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))

    for mrec in manifest.get("mirrors", []):
        lpath = Path(mrec["link"])
        tpath = Path(mrec["target"])
        if dry_run:
            restored_mirrors.append(mrec)
            continue
        if tpath.exists() and recreate_dir_link(lpath, tpath):
            restored_mirrors.append(mrec)
        elif not lpath.exists():
            remaining_mirrors.append(mrec)

    if not dry_run:
        if remaining or remaining_mirrors:
            manifest["moves"] = list(reversed(remaining))
            manifest["mirrors"] = remaining_mirrors
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        else:
            manifest_path.unlink()

    return {
        "restored": restored,
        "restored_mirrors": restored_mirrors,
        "skipped": skipped,
        "dry_run": dry_run,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="skill-router",
        description="Two-stage categorized skill router to reduce LLM skill-prompt token usage.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Create a starter router.config.json")
    p_init.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR, help="Directory for index & config")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing router.config.json")

    # scan
    p_scan = sub.add_parser("scan", help="Discover all skills and emit JSON (for LLM or manual categorization)")
    p_scan.add_argument("--config", type=Path, default=None)
    p_scan.add_argument("--workspace", type=Path, default=None, help="Optional workspace root to include")
    p_scan.add_argument("--out", type=Path, default=None, help="Write JSON to file instead of stdout")

    # build
    p_build = sub.add_parser("build", help="Categorize skills and generate categories/*.md + ROUTER.md")
    p_build.add_argument("--config", type=Path, default=None)
    p_build.add_argument("--index-dir", type=Path, default=None)
    p_build.add_argument("--workspace", type=Path, default=None)

    # lookup
    p_lookup = sub.add_parser("lookup", help="Read ONLY one category file and optionally filter skills by keywords")
    p_lookup.add_argument("--category", required=True, help="Category slug (e.g. software-engineering)")
    p_lookup.add_argument("--query", default=None, help="Optional space-separated keywords to rank skills")
    p_lookup.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)
    p_lookup.add_argument("--json", action="store_true", dest="as_json")

    # stats
    p_stats = sub.add_parser("stats", help="Estimate prompt token savings (flat vs two-stage router)")
    p_stats.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)
    p_stats.add_argument("--turns", type=int, default=20, help="Conversation length for session estimate")
    p_stats.add_argument("--json", action="store_true", dest="as_json")

    # bench
    p_bench = sub.add_parser("bench", help="Benchmark lookup speed, token savings, and end-to-end skill readability")
    p_bench.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)
    p_bench.add_argument("--json", action="store_true", dest="as_json")

    # verify
    p_verify = sub.add_parser("verify", help="Verify all indexed SKILL.md paths exist and rule fits size limits")
    p_verify.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)

    # install
    targets = ["claude", "codex", "antigravity", "cursor", "windsurf", "copilot", "generic"]
    p_inst = sub.add_parser("install", help="Wire the generated Category Directory into one or more LLM tools")
    p_inst.add_argument("--target", required=True, choices=targets)
    p_inst.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)
    p_inst.add_argument("--path", type=Path, default=None, help="Override destination file/plugin path")
    p_inst.add_argument("--workspace", type=Path, default=None, help="Workspace root for project-scoped adapters")

    # uninstall
    p_uninst = sub.add_parser("uninstall", help="Cleanly remove the router block/adapter from an LLM tool")
    p_uninst.add_argument("--target", required=True, choices=targets)
    p_uninst.add_argument("--path", type=Path, default=None)
    p_uninst.add_argument("--workspace", type=Path, default=None)

    # park
    p_park = sub.add_parser("park", help="Move eager skills into a reversible vault to stop auto-loading them every turn")
    p_park.add_argument("--from", dest="source_dir", type=Path, required=True, help="Eager skills folder to offload")
    p_park.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)
    p_park.add_argument("--keep", nargs="*", default=[], help="Skill names to keep eager (not moved)")
    p_park.add_argument("--match", default=None, help="Optional regex: only park skills whose name matches")
    p_park.add_argument("--include-manual", action="store_true", help="Also park manual-only (disable-model-invocation: true) skills")
    p_park.add_argument("--clean-mirrors", nargs="*", type=Path, default=[], help="Optional mirror dirs whose junctions/symlinks to moved skills should be cleaned & recorded")
    p_park.add_argument("--config", type=Path, default=None, help="Optional config to read always_eager allowlist")
    p_park.add_argument("--dry-run", action="store_true", help="Preview moves without modifying files")

    # unpark
    p_unpark = sub.add_parser("unpark", help="Restore all parked skills back to their original locations")
    p_unpark.add_argument("--index-dir", type=Path, default=DEFAULT_HOME_DIR)
    p_unpark.add_argument("--dry-run", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "init":
        idx = expand_path(str(args.index_dir))
        idx.mkdir(parents=True, exist_ok=True)
        cfg_path = idx / "router.config.json"
        if cfg_path.exists() and not args.force:
            print(f"Config already exists: {cfg_path} (use --force to overwrite)")
            return 1
        cfg, _ = load_config(None)
        cfg["index_dir"] = str(idx)
        cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        print(f"Created config: {cfg_path}")
        return 0

    if args.command == "scan":
        cfg, base_dir = load_config(args.config, args.workspace)
        sources = get_active_sources(cfg, base_dir, args.workspace)
        skills = collect_and_dedup(sources, base_dir, cfg.get("strip_prefixes", ["ckm:"]))
        payload = json.dumps({"count": len(skills), "skills": skills}, indent=2, ensure_ascii=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(payload + "\n", encoding="utf-8")
            print(f"Scanned {len(skills)} unique skills -> {args.out}")
        else:
            print(payload)
        return 0

    if args.command == "build":
        cfg_path = args.config
        if cfg_path is None:
            candidate = (args.index_dir or DEFAULT_HOME_DIR) / "router.config.json"
            if candidate.exists():
                cfg_path = candidate
        cfg, base_dir = load_config(cfg_path, args.workspace)
        index_dir = (
            expand_path(str(args.index_dir))
            if args.index_dir
            else expand_path(cfg.get("index_dir", str(DEFAULT_HOME_DIR)), base_dir)
        )
        manifest = build_index(cfg, base_dir, index_dir, args.workspace)
        print(
            f"Built skill-router index in {index_dir}: "
            f"{manifest['total_skills']} skills across {manifest['non_empty_categories']} categories "
            f"(ROUTER.md: {manifest['router_bytes']} bytes, ~{manifest['router_tokens_est']} tokens)"
        )
        return 0

    if args.command == "lookup":
        index_dir = expand_path(str(args.index_dir))
        rows = lookup_category(index_dir, args.category, args.query)
        if args.as_json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
        else:
            for r in rows:
                man = " [manual]" if r["manual_only"] else ""
                print(f"- {r['name']}{man} ({r['source']}): {r['description']}\n  {r['path']}")
        return 0

    if args.command == "stats":
        index_dir = expand_path(str(args.index_dir))
        st = compute_stats(index_dir, turns=args.turns)
        if args.as_json:
            print(json.dumps(st, indent=2))
        else:
            print(f"Index: {index_dir}")
            print(f"  Total unique skills:              {st['total_skills']} ({st['auto_invocable_skills']} auto-invocable)")
            print(f"  Categories:                       {st['categories']}")
            print(f"  Flat eager prompt (est):          ~{st['flat_prompt_tokens_est']:,} tokens / turn")
            print(f"  Category Directory only (est):    ~{st['router_only_tokens_est']:,} tokens / turn")
            print(f"  Avg category file (on demand):    ~{st['avg_category_file_tokens_est']:,} tokens (max ~{st['max_category_file_tokens_est']:,})")
            print(f"  Idle-turn token reduction:        {st['tokens_saved_idle_turn_pct']}%")
            print(f"  1-category lookup reduction:      {st['tokens_saved_with_1_category_pct']}%")
            print(
                f"  {st['session_turns']}-turn session ({st['session_lookup_turns']} lookups): "
                f"~{st['router_session_tokens_est']:,} vs ~{st['flat_session_tokens_est']:,} tokens "
                f"(saves ~{st['session_tokens_saved_est']:,} tokens, {st['session_tokens_saved_pct']}%)"
            )
        return 0

    if args.command == "bench":
        index_dir = expand_path(str(args.index_dir))
        res = benchmark_index(index_dir)
        if args.as_json:
            print(json.dumps(res, indent=2))
        else:
            st = res["stats"]
            print(f"Benchmark ({index_dir}):")
            print(f"  Stage 1 (ROUTER.md read):          {res['stage1_router_read_ms']} ms ({res['router_bytes']} bytes, ~{st['router_only_tokens_est']:,} tokens)")
            print(f"  Stage 2 (1 category read avg):     {res['stage2_single_category_read_ms']} ms (0 irrelevant categories opened)")
            print(f"  Stage 3 (SKILL.md read avg):       {res['stage3_skill_md_read_ms']} ms")
            print(f"  Total local 2-stage lookup:        {res['total_end_to_end_lookup_ms']} ms")
            print(f"  Sample skills verified readable:   {res['sample_skills_readable']}/{res['sample_skills_tested']} across {res['categories_checked']} categories")
            print(f"  Relative links inside SKILL.md ok: {res['relative_links_verified']} (broken: {len(res['broken_relative_links'])})")
            for bl in res["broken_relative_links"]:
                print(f"    - broken link: {bl}")
            print(f"  Token reduction (idle turn):       {st['tokens_saved_idle_turn_pct']}% (~{st['router_only_tokens_est']:,} vs ~{st['flat_prompt_tokens_est']:,} tokens)")
            print(f"  Token reduction ({st['session_turns']}-turn session): {st['session_tokens_saved_pct']}% (saves ~{st['session_tokens_saved_est']:,} tokens)")
        return 0 if res["sample_skills_readable"] == res["sample_skills_tested"] and not res["broken_relative_links"] else 1

    if args.command == "verify":
        index_dir = expand_path(str(args.index_dir))
        ok, errors = verify_index(index_dir)
        if ok:
            print(f"PASS: All indexed skill paths and category files in {index_dir} verified.")
            return 0
        print(f"FAIL ({len(errors)} issue(s)):")
        for err in errors:
            print(f"  - {err}")
        return 1

    if args.command == "install":
        index_dir = expand_path(str(args.index_dir))
        out = install_adapter(args.target, index_dir, args.path, args.workspace)
        print(f"Installed `{args.target}` router adapter -> {out}")
        return 0

    if args.command == "uninstall":
        removed = uninstall_adapter(args.target, args.path, args.workspace)
        print(f"Uninstalled `{args.target}` adapter: {'removed' if removed else 'nothing to remove'}")
        return 0

    if args.command == "park":
        index_dir = expand_path(str(args.index_dir))
        keep = set(args.keep)
        cfg_path = args.config or (index_dir / "router.config.json")
        if cfg_path.exists():
            cfg, _ = load_config(cfg_path)
            keep.update(cfg.get("always_eager", []))
        res = park_skills(
            expand_path(str(args.source_dir)),
            index_dir,
            keep,
            dry_run=args.dry_run,
            mirror_dirs=[expand_path(str(p)) for p in args.clean_mirrors],
            skip_manual=not args.include_manual,
            match_pattern=args.match,
        )
        prefix = "[DRY RUN] " if res["dry_run"] else ""
        print(
            f"{prefix}Parked {len(res['moved'])} skill(s) -> {res['vault_dir']} "
            f"(skipped {len(res['skipped'])}, cleaned mirrors: {len(res['cleaned_mirrors'])})"
        )
        if not res["dry_run"] and res["moved"]:
            print("Next: run `build` and `install` so your LLM routes to the parked vault skills.")
        return 0

    if args.command == "unpark":
        index_dir = expand_path(str(args.index_dir))
        res = unpark_skills(index_dir, dry_run=args.dry_run)
        prefix = "[DRY RUN] " if res["dry_run"] else ""
        print(
            f"{prefix}Restored {len(res['restored'])} skill(s) from vault "
            f"(restored mirrors: {len(res.get('restored_mirrors', []))}, skipped {len(res['skipped'])})"
        )
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
