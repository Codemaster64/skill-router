import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import skill_router as sr  # noqa: E402


def write_skill(root: Path, folder: str, name: str, desc: str, manual: bool = False, extra_body: str = "") -> Path:
    sdir = root / folder
    sdir.mkdir(parents=True, exist_ok=True)
    fm = [
        "---",
        f"name: {name}",
        f"description: >-\n  {desc}",
    ]
    if manual:
        fm.append("disable-model-invocation: true")
    fm.append("---")
    fm.append(f"# {name}\n\n{extra_body}")
    skill_md = sdir / "SKILL.md"
    skill_md.write_text("\n".join(fm) + "\n", encoding="utf-8")
    return sdir


class SkillRouterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_frontmatter_parsing_and_manual_flag(self) -> None:
        sdir = write_skill(
            self.tmp / "skills",
            "budget-audit",
            "budget-audit",
            "Audit monthly household budgets and flag recurring subscription waste.",
            manual=True,
        )
        info = sr.parse_skill_md(sdir / "SKILL.md")
        self.assertIsNotNone(info)
        assert info is not None
        self.assertEqual(info["name"], "budget-audit")
        self.assertTrue(info["manual_only"])
        self.assertIn("subscription waste", info["description"])

    def test_generic_arbitrary_domains_and_two_stage_lookup(self) -> None:
        """Proves skill-router works on arbitrary non-software domains (cooking, finance, legal)."""
        skills_dir = self.tmp / "eager_skills"
        write_skill(skills_dir, "sourdough-starter", "sourdough-starter", "Maintain sourdough fermentation schedules and hydration ratios.")
        write_skill(skills_dir, "tax-loss-harvest", "tax-loss-harvest", "Identify tax-loss harvesting lots across brokerage statements.")
        write_skill(skills_dir, "lease-reviewer", "lease-reviewer", "Review residential lease agreements for hidden renewal clauses.")

        cfg = {
            "auto_discover": False,
            "sources": [{"name": "local", "path": str(skills_dir), "mode": "flat", "priority": 1}],
            "categories": [
                {"slug": "culinary", "title": "Culinary & Baking", "description": "Cooking, baking, fermentation, recipes.", "keywords": ["sourdough", "baking", "fermentation"]},
                {"slug": "finance", "title": "Personal Finance & Tax", "description": "Tax, investing, budgeting, brokerage.", "keywords": ["tax", "brokerage", "budget"]},
                {"slug": "legal", "title": "Contracts & Legal", "description": "Leases, contracts, compliance.", "keywords": ["lease", "contract", "legal"]},
            ],
            "skill_category_map": {},
        }
        idx = self.tmp / "index"
        manifest = sr.build_index(cfg, None, idx)
        self.assertEqual(manifest["total_skills"], 3)
        self.assertEqual(manifest["non_empty_categories"], 3)

        ok, errors = sr.verify_index(idx)
        self.assertTrue(ok, f"Verify failed: {errors}")

        # Stage-2 lookup reads ONLY the requested category
        hits = sr.lookup_category(idx, "finance", "tax")
        self.assertEqual([h["name"] for h in hits], ["tax-loss-harvest"])
        self.assertTrue(Path(hits[0]["path"]).is_file())

    def test_token_savings_and_speed_at_scale(self) -> None:
        """Proves real >80% token reduction and fast lookup on a 120-skill library."""
        skills_dir = self.tmp / "many_skills"
        domains = [
            ("alpha", "Alpha domain workflows for industrial robotics control, inverse kinematics, sensor calibration, and trajectory verification."),
            ("beta", "Beta domain workflows for cloud SQL schema design, query optimization, ETL orchestration, and telemetry observability."),
            ("gamma", "Gamma domain workflows for UI typography, CSS layout engineering, spring physics motion, and accessibility audits."),
            ("delta", "Delta domain workflows for statutory interpretation, contract redlining, regulatory filings, and compliance memos."),
            ("epsilon", "Epsilon domain workflows for molecular docking, conformer generation, assay curation, and ADMET scoring."),
            ("zeta", "Zeta domain workflows for 3D mesh retopology, UV unwrapping, PBR shader baking, and game engine export."),
        ]
        for dom, desc in domains:
            for i in range(20):
                write_skill(
                    skills_dir,
                    f"{dom}-tool-{i:02d}",
                    f"{dom}-tool-{i:02d}",
                    f"Specialized {dom} procedure #{i}: {desc}",
                )

        cfg = {
            "auto_discover": False,
            "sources": [{"name": "shared", "path": str(skills_dir), "mode": "flat", "priority": 1}],
            "categories": [
                {"slug": dom, "title": f"{dom.title()} Domain", "description": desc, "name_prefixes": [f"{dom}-"]}
                for dom, desc in domains
            ],
            "skill_category_map": {},
        }
        idx = self.tmp / "index"
        sr.build_index(cfg, None, idx)
        bench = sr.benchmark_index(idx)
        st = bench["stats"]

        self.assertEqual(st["total_skills"], 120)
        self.assertEqual(st["categories"], 6)
        self.assertGreater(st["tokens_saved_idle_turn_pct"], 80.0)
        self.assertGreater(st["session_tokens_saved_pct"], 75.0)
        self.assertEqual(bench["sample_skills_readable"], bench["sample_skills_tested"])
        self.assertEqual(bench["broken_relative_links"], [])
        self.assertLess(bench["total_end_to_end_lookup_ms"], 200.0)

    def test_park_keeps_skills_and_helper_scripts_fully_usable_and_unpark_restores(self) -> None:
        """
        End-to-end usability proof:
        1. Create a skill with SKILL.md + ./scripts/calc.py + ./references/notes.md.
        2. Park it into vault/ (keeping an always_eager skill in place).
        3. Build index -> route via Category -> read SKILL.md -> execute ./scripts/calc.py!
        4. Unpark -> verify exact restoration to original folder.
        """
        eager = self.tmp / "eager_skills"
        keep_dir = write_skill(eager, "daily-tdd", "daily-tdd", "Run test-driven development red-green-refactor loop.")
        parked_dir = write_skill(
            eager,
            "beam-calc",
            "beam-calc",
            "Calculate cantilever beam deflection in mechanical CAD using [calc.py](./scripts/calc.py) and [notes.md](./references/notes.md).",
            extra_body="Run [calc.py](./scripts/calc.py) and consult [notes.md](./references/notes.md).",
        )
        (parked_dir / "scripts").mkdir()
        (parked_dir / "scripts" / "calc.py").write_text("print('DEFLECTION_OK=0.42mm')\n", encoding="utf-8")
        (parked_dir / "references").mkdir()
        (parked_dir / "references" / "notes.md").write_text("# Beam Formula\nE*I\n", encoding="utf-8")

        idx = self.tmp / "router_home"

        # Dry run must not move anything
        dry = sr.park_skills(eager, idx, keep_eager={"daily-tdd"}, dry_run=True)
        self.assertEqual(len(dry["moved"]), 1)
        self.assertTrue(parked_dir.exists())

        # Real park moves beam-calc -> vault/beam-calc, leaves daily-tdd eager
        res = sr.park_skills(eager, idx, keep_eager={"daily-tdd"}, dry_run=False)
        self.assertEqual(len(res["moved"]), 1)
        self.assertTrue(keep_dir.exists())
        self.assertFalse(parked_dir.exists())
        self.assertTrue((idx / "vault" / "beam-calc" / "SKILL.md").is_file())

        # Build index (auto_discover=False still automatically includes idx/vault!)
        cfg = {
            "auto_discover": False,
            "sources": [{"name": "eager", "path": str(eager), "mode": "flat", "priority": 1}],
            "categories": [
                {"slug": "cad", "title": "CAD & Mechanics", "description": "Mechanical CAD and beam analysis.", "keywords": ["beam", "cad"]},
                {"slug": "dev", "title": "Software Dev", "description": "TDD and coding.", "keywords": ["tdd"]},
            ],
            "skill_category_map": {},
        }
        manifest = sr.build_index(cfg, None, idx)
        self.assertEqual(manifest["total_skills"], 2)

        # Simulate agent Stage-2 lookup -> Stage-3 read SKILL.md -> execute sibling helper script!
        hits = sr.lookup_category(idx, "cad", "beam")
        self.assertEqual(len(hits), 1)
        skill_md_path = Path(hits[0]["path"])
        self.assertTrue(skill_md_path.is_file())

        # Resolve relative script & reference inside the parked skill's parent directory
        script_path = (skill_md_path.parent / "scripts" / "calc.py").resolve()
        ref_path = (skill_md_path.parent / "references" / "notes.md").resolve()
        self.assertTrue(script_path.is_file())
        self.assertTrue(ref_path.is_file())

        proc = subprocess.run([sys.executable, str(script_path)], capture_output=True, text=True, check=True)
        self.assertEqual(proc.stdout.strip(), "DEFLECTION_OK=0.42mm")

        # Benchmark confirms relative links verify cleanly
        bench = sr.benchmark_index(idx)
        self.assertEqual(bench["broken_relative_links"], [])
        self.assertGreaterEqual(bench["relative_links_verified"], 2)

        # Unpark restores everything back to exact original folder
        restored = sr.unpark_skills(idx, dry_run=False)
        self.assertEqual(len(restored["restored"]), 1)
        self.assertTrue((parked_dir / "scripts" / "calc.py").is_file())
        self.assertTrue((parked_dir / "references" / "notes.md").is_file())
        self.assertFalse((idx / "vault-manifest.json").exists())

    def test_park_skips_manual_only_and_restores_mirror_junctions(self) -> None:
        eager = self.tmp / "agents_skills"
        mirror = self.tmp / "claude_skills"
        mirror.mkdir()
        moved_src = write_skill(eager, "ue-physics", "ue-physics", "Unreal physics collision setup.")
        manual_src = write_skill(eager, "handoff", "handoff", "Manual handoff command.", manual=True)
        other_src = write_skill(eager, "tdd", "tdd", "Test driven development.")

        # Create real NTFS junction (Windows) or symlink (Unix) in mirror dir
        link_path = mirror / "ue-physics"
        self.assertTrue(sr.recreate_dir_link(link_path, moved_src))
        self.assertTrue(sr.is_link_or_junction(link_path))

        idx = self.tmp / "vault_idx"
        res = sr.park_skills(
            eager,
            idx,
            keep_eager=set(),
            dry_run=False,
            mirror_dirs=[mirror],
            skip_manual=True,
            match_pattern=r"^ue-",
        )
        self.assertEqual([m["skill"] for m in res["moved"]], ["ue-physics"])
        self.assertEqual(len(res["cleaned_mirrors"]), 1)
        self.assertFalse(link_path.exists())
        self.assertTrue(manual_src.exists())
        self.assertTrue(other_src.exists())

        # Unpark must restore BOTH original dir AND mirror junction!
        un = sr.unpark_skills(idx, dry_run=False)
        self.assertEqual(len(un["restored"]), 1)
        self.assertEqual(len(un["restored_mirrors"]), 1)
        self.assertTrue((moved_src / "SKILL.md").is_file())
        self.assertTrue(sr.is_link_or_junction(link_path))
        self.assertTrue((link_path / "SKILL.md").is_file())

    def test_all_llm_adapters_idempotent_install_and_clean_uninstall(self) -> None:
        skills_dir = self.tmp / "s"
        write_skill(skills_dir, "demo-skill", "demo-skill", "A demo workflow for verifying adapter installation.")
        cfg = {
            "auto_discover": False,
            "sources": [{"name": "s", "path": str(skills_dir), "mode": "flat", "priority": 1}],
            "categories": [{"slug": "demo", "title": "Demo", "description": "Demo workflows.", "keywords": ["demo"]}],
        }
        idx = self.tmp / "idx"
        sr.build_index(cfg, None, idx)

        # Delimited adapters preserve existing user text across install -> re-install -> uninstall
        for target, fname in [
            ("claude", "CLAUDE.md"),
            ("codex", "AGENTS.md"),
            ("copilot", "copilot-instructions.md"),
            ("generic", "GENERIC.md"),
        ]:
            fpath = self.tmp / target / fname
            fpath.parent.mkdir(parents=True, exist_ok=True)
            fpath.write_text("# My Personal Rules\nKeep commits small.\n", encoding="utf-8")

            sr.install_adapter(target, idx, custom_path=fpath)
            first = fpath.read_text(encoding="utf-8")
            self.assertIn("# My Personal Rules", first)
            self.assertIn(sr.MARKER_START, first)
            self.assertEqual(first.count(sr.MARKER_START), 1)

            # Re-install must be idempotent (no duplicate blocks)
            sr.install_adapter(target, idx, custom_path=fpath)
            second = fpath.read_text(encoding="utf-8")
            self.assertEqual(first, second)

            # Uninstall must remove ONLY the skill-router block
            self.assertTrue(sr.uninstall_adapter(target, custom_path=fpath))
            after = fpath.read_text(encoding="utf-8")
            self.assertIn("# My Personal Rules", after)
            self.assertNotIn(sr.MARKER_START, after)

        # Dedicated-file adapters (antigravity, cursor, windsurf)
        agy_dir = self.tmp / "agy_plugin"
        out_agy = sr.install_adapter("antigravity", idx, custom_path=agy_dir)
        self.assertTrue(out_agy.is_file())
        self.assertTrue((agy_dir / "plugin.json").is_file())
        self.assertTrue(sr.uninstall_adapter("antigravity", custom_path=agy_dir))
        self.assertFalse(agy_dir.exists())

        ws = self.tmp / "workspace"
        for target in ("cursor", "windsurf"):
            out = sr.install_adapter(target, idx, scope_root=ws)
            self.assertTrue(out.is_file())
            self.assertTrue(sr.uninstall_adapter(target, scope_root=ws))
            self.assertFalse(out.exists())

    def test_word_boundary_matching_prevents_false_positives(self) -> None:
        """'fea' must not match 'feature' or 'fear', and 'ui' must not match 'build'."""
        skills_dir = self.tmp / "boundary_skills"
        write_skill(skills_dir, "feature-tdd", "feature-tdd", "Use when implementing any feature or bugfix with TDD.")
        write_skill(skills_dir, "static-fea", "static-fea", "Run linear static FEA stress analysis on FreeCAD assemblies.")
        write_skill(skills_dir, "build-pipeline", "build-pipeline", "Optimize CI/CD build pipelines on cloud runners.")

        cfg = {
            "auto_discover": False,
            "sources": [{"name": "local", "path": str(skills_dir), "mode": "flat", "priority": 1}],
            "categories": sr.DEFAULT_CATEGORIES,
            "skill_category_map": {},
        }
        idx = self.tmp / "b_idx"
        manifest = sr.build_index(cfg, None, idx)
        by_name = {s["name"]: s["category"] for s in manifest["skills"]}
        self.assertEqual(by_name["feature-tdd"], "software-engineering")
        self.assertEqual(by_name["static-fea"], "3d-cad-and-creative")
        self.assertEqual(by_name["build-pipeline"], "cloud-data-devops")

        # Lookup 'FEA' in 3d-cad-and-creative must return only static-fea
        hits = sr.lookup_category(idx, "3d-cad-and-creative", "FEA")
        self.assertEqual([h["name"] for h in hits], ["static-fea"])

    def test_cli_end_to_end_invocation(self) -> None:
        skills_dir = self.tmp / "cli_skills"
        write_skill(skills_dir, "git-rebase-helper", "git-rebase-helper", "Safely resolve complex git rebase conflicts.")
        idx = self.tmp / "cli_idx"
        cfg_path = idx / "router.config.json"
        idx.mkdir()
        cfg_path.write_text(
            json.dumps(
                {
                    "index_dir": str(idx),
                    "auto_discover": False,
                    "sources": [{"name": "local", "path": str(skills_dir), "mode": "flat", "priority": 1}],
                    "categories": sr.DEFAULT_CATEGORIES,
                }
            ),
            encoding="utf-8",
        )
        for cmd in (
            ["build", "--config", str(cfg_path)],
            ["verify", "--index-dir", str(idx)],
            ["stats", "--index-dir", str(idx)],
            ["bench", "--index-dir", str(idx)],
            ["lookup", "--index-dir", str(idx), "--category", "software-engineering", "--query", "git"],
        ):
            rc = sr.main(cmd)
            self.assertEqual(rc, 0, f"CLI command failed: {cmd}")


if __name__ == "__main__":
    unittest.main()
