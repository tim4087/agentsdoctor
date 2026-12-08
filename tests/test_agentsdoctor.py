#!/usr/bin/env python3
"""Hermetic tests for agentsdoctor: pure filesystem, no network, no git."""

import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_loader = importlib.machinery.SourceFileLoader(
    "agentsdoctor_mod", os.path.join(ROOT, "agentsdoctor"))
_spec = importlib.util.spec_from_loader("agentsdoctor_mod", _loader)
ad = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ad)

SHIM = ad.CLAUDE_SHIM
SOURCE = "# House rules\n\n- tests first\n- small commits\n"


class Base(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agentsdoctor-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def write(self, rel, content):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path) or self.tmp, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return path

    def read(self, rel):
        with open(os.path.join(self.tmp, rel), encoding="utf-8") as fh:
            return fh.read()

    def repo(self, source=True, claude=None, copilot=None, cursorrules=False,
             extra=None):
        """Build a synthetic repo. claude: None/'shim'/'fat'; copilot:
        None/'sync'/'stale'/'manual'."""
        if source:
            self.write("AGENTS.md", SOURCE)
        if claude == "shim":
            self.write("CLAUDE.md", SHIM)
        elif claude == "fat":
            self.write("CLAUDE.md", "# Claude rules\n\n- always do X\n" * 5)
        if copilot == "sync":
            self.write(".github/copilot-instructions.md",
                       ad.expected_copilot_copy(SOURCE))
        elif copilot == "stale":
            self.write(".github/copilot-instructions.md",
                       ad.expected_copilot_copy("# old source\n"))
        elif copilot == "manual":
            self.write(".github/copilot-instructions.md", "# my own rules\n")
        if cursorrules:
            self.write(".cursorrules", "legacy rules\n")
        for rel, content in (extra or {}).items():
            self.write(rel, content)
        return self.tmp

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = ad.main(list(argv))
        return rc, out.getvalue(), err.getvalue()


# ---------------------------------------------------------------------------
# classification helpers
# ---------------------------------------------------------------------------

class TestClassify(unittest.TestCase):

    def test_thin_shim_detected(self):
        self.assertTrue(ad.is_claude_shim("@AGENTS.md\n"))
        self.assertTrue(ad.is_claude_shim(
            "Some note\n\n@AGENTS.md\n\nOne more\n"))

    def test_fat_file_is_not_shim(self):
        text = "@AGENTS.md\n" + "line\n" * 20
        self.assertFalse(ad.is_claude_shim(text))

    def test_no_import_is_not_shim(self):
        self.assertFalse(ad.is_claude_shim("# rules\n- be nice\n"))

    def test_missing_is_not_shim(self):
        self.assertFalse(ad.is_claude_shim(None))

    def test_import_path_variants(self):
        self.assertTrue(ad.is_claude_shim("@./AGENTS.md\n"))
        self.assertTrue(ad.is_claude_shim("@AGENTS.md extra\n"))

    def test_managed_marker(self):
        self.assertTrue(ad.is_managed(SHIM))
        self.assertFalse(ad.is_managed("@AGENTS.md\n"))
        self.assertFalse(ad.is_managed(None))

    def test_expected_copilot_copy_roundtrip(self):
        copy = ad.expected_copilot_copy(SOURCE)
        self.assertTrue(copy.startswith(ad.MANAGED_MARKER))
        self.assertIn(SOURCE, copy)

    def test_band_thresholds(self):
        self.assertEqual(ad.band(100), "healthy")
        self.assertEqual(ad.band(80), "healthy")
        self.assertEqual(ad.band(79), "warning")
        self.assertEqual(ad.band(49), "critical")

    def test_nonempty_lines(self):
        self.assertEqual(ad.nonempty_lines("\na\n  \nb\n"), ["a", "b"])


# ---------------------------------------------------------------------------
# audit: scoring matrix
# ---------------------------------------------------------------------------

class TestAudit(Base):

    def test_perfect_repo(self):
        self.repo(source=True, claude="shim", copilot="sync",
                  extra={"GEMINI.md": "x\n",
                         ".cursor/rules/x.mdc": "r\n"})
        rec = ad.audit_repo(self.tmp)
        # 40 + 20 + 15 + 10 + 10 (2 tools x5)
        self.assertEqual(rec["score"], 95)
        self.assertEqual(rec["band"], "healthy")
        self.assertEqual(rec["issues"], [])

    def test_source_only(self):
        self.repo(source=True)
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["score"], 50)  # source 40 + no-legacy 10
        self.assertIn("no-claude", rec["issues"])
        self.assertIn("copilot-missing", rec["issues"])
        self.assertIn("low-coverage", rec["issues"])

    def test_empty_repo(self):
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["score"], 10)  # no legacy only
        self.assertIn("no-source", rec["issues"])

    def test_fat_claude_duplicate(self):
        self.repo(source=True, claude="fat")
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["claude_state"], "fat")
        self.assertIn("claude-duplicate", rec["issues"])
        # 40 + 0 + 0 + 10
        self.assertEqual(rec["score"], 50)

    def test_stale_copilot(self):
        self.repo(source=True, copilot="stale")
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["copilot_state"], "stale")
        self.assertIn("copilot-stale", rec["issues"])

    def test_manual_copilot(self):
        self.repo(source=True, copilot="manual")
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["copilot_state"], "unmanaged")
        self.assertIn("copilot-unmanaged", rec["issues"])

    def test_orphan_copilot(self):
        self.repo(source=False, copilot="sync")
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["copilot_state"], "orphan")
        self.assertIn("copilot-orphan", rec["issues"])

    def test_legacy_cursorrules(self):
        self.repo(source=True, cursorrules=True)
        rec = ad.audit_repo(self.tmp)
        self.assertIn("legacy:.cursorrules", rec["issues"])
        self.assertEqual(rec["score"], 40)  # no-legacy points lost

    def test_coverage_bonus_capped(self):
        extra = {"GEMINI.md": "x\n", ".cursor/rules/a.mdc": "x\n",
                 ".windsurf/rules/b.md": "x\n", "CONVENTIONS.md": "x\n"}
        self.repo(source=True, extra=extra)
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(len(rec["coverage"]), 4)
        # 40 (source) + 10 (no legacy) + min(15, 4*5)
        self.assertEqual(rec["score"], 65)

    def test_coverage_dir_with_files_counts(self):
        self.repo(source=True, extra={".cursor/rules/.keep": ""})
        os.makedirs(os.path.join(self.tmp, ".windsurf/rules"), exist_ok=True)
        rec = ad.audit_repo(self.tmp)
        # .keep is not a rule file, empty dir is not a config
        self.assertNotIn("cursor", rec["coverage"])
        self.assertNotIn("windsurf", rec["coverage"])

    def test_opencode_dir_counts(self):
        self.repo(source=True, extra={".opencode/agent/note.md": "x\n"})
        rec = ad.audit_repo(self.tmp)
        self.assertIn("opencode", rec["coverage"])

    def test_nested_agents_md_found(self):
        self.repo(source=True,
                  extra={"src/AGENTS.md": "nested\n",
                         "docs/AGENTS.md": "nested2\n"})
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(sorted(rec["nested"]),
                         ["docs/AGENTS.md", "src/AGENTS.md"])

    def test_root_agents_md_not_nested(self):
        self.repo(source=True)
        rec = ad.audit_repo(self.tmp)
        self.assertEqual(rec["nested"], [])

    def test_next_hint_chain(self):
        self.repo(source=False)
        rec = ad.audit_repo(self.tmp)
        self.assertIn("AGENTS.md", rec["next"])
        self.repo(source=True, claude="fat")
        rec = ad.audit_repo(self.tmp)
        self.assertIn("--force", rec["next"])


# ---------------------------------------------------------------------------
# CLI: audit
# ---------------------------------------------------------------------------

class TestCLI(Base):

    def test_default_command_audits_cwd(self):
        self.repo(source=True, claude="shim", copilot="sync")
        cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, cwd)
        rc, out, _ = self.run_cli()
        self.assertEqual(rc, 0)
        self.assertIn("score:", out)
        self.assertIn("AGENTS.md", out)

    def test_audit_path_argument(self):
        self.repo(source=True)
        rc, out, _ = self.run_cli("audit", self.tmp)
        self.assertEqual(rc, 0)
        self.assertIn(self.tmp, out)

    def test_audit_json_roundtrip(self):
        self.repo(source=True, claude="shim")
        rc, out, _ = self.run_cli("audit", self.tmp, "--json")
        data = json.loads(out)
        self.assertEqual(data["tool"], "agentsdoctor")
        self.assertEqual(data["repo"]["claude_state"], "shim")
        self.assertIn("checks", data["repo"])

    def test_fail_below_exits_one(self):
        self.repo(source=False)
        rc, _, err = self.run_cli("audit", self.tmp, "--fail-below", "50")
        self.assertEqual(rc, 1)

    def test_fail_below_passes(self):
        self.repo(source=True, claude="shim", copilot="sync")
        rc, _, _ = self.run_cli("audit", self.tmp, "--fail-below", "50")
        self.assertEqual(rc, 0)

    def test_version_command(self):
        rc, out, _ = self.run_cli("version")
        self.assertEqual(rc, 0)
        self.assertIn(ad.VERSION, out)

    def test_bare_command_and_subcommand_get_default_path(self):
        # both "agentsdoctor" and "agentsdoctor audit" should work
        rc, out, _ = self.run_cli("audit")
        self.assertEqual(rc, 0)

    def test_not_a_directory_is_error(self):
        rc, _, err = self.run_cli("audit", os.path.join(self.tmp, "nope"))
        self.assertEqual(rc, 2)
        self.assertIn("not a directory", err)


# ---------------------------------------------------------------------------
# sync
# ---------------------------------------------------------------------------

class TestSync(Base):

    def test_dry_run_writes_nothing(self):
        self.repo(source=True)
        rc, out, _ = self.run_cli("sync", self.tmp)
        self.assertIn("dry run", out)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "CLAUDE.md")))
        self.assertIn("would create", out)

    def test_sync_yes_writes_shim_and_copy(self):
        self.repo(source=True)
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes")
        self.assertEqual(rc, 0)
        self.assertEqual(self.read("CLAUDE.md"), SHIM)
        copilot = self.read(".github/copilot-instructions.md")
        self.assertIn(SOURCE, copilot)
        self.assertIn("next:", out)

    def test_sync_creates_github_dir(self):
        self.repo(source=True)
        self.run_cli("sync", self.tmp, "--yes", "--tools", "copilot")
        self.assertTrue(os.path.exists(
            os.path.join(self.tmp, ".github/copilot-instructions.md")))

    def test_sync_only_selected_tool(self):
        self.repo(source=True)
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes",
                                  "--tools", "copilot")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "CLAUDE.md")))

    def test_sync_refreshes_shim(self):
        self.repo(source=True, claude="shim")
        self.run_cli("sync", self.tmp, "--yes")
        self.assertEqual(self.read("CLAUDE.md"), SHIM)

    def test_sync_refuses_fat_claude_without_force(self):
        self.repo(source=True, claude="fat")
        original = self.read("CLAUDE.md")
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes")
        self.assertIn("pass --force", out)
        self.assertEqual(self.read("CLAUDE.md"), original)  # untouched

    def test_sync_force_overwrites_fat(self):
        self.repo(source=True, claude="fat")
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes", "--force")
        self.assertEqual(self.read("CLAUDE.md"), SHIM)

    def test_sync_refuses_manual_copilot_without_force(self):
        self.repo(source=True, copilot="manual")
        original = self.read(".github/copilot-instructions.md")
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes")
        self.assertIn("--force", out)
        self.assertEqual(self.read(".github/copilot-instructions.md"),
                         original)

    def test_sync_skips_in_sync_files(self):
        self.repo(source=True, copilot="sync")
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes",
                                  "--tools", "copilot")
        self.assertIn("already in sync", out)

    def test_sync_without_source_is_error(self):
        self.repo(source=False)
        rc, _, err = self.run_cli("sync", self.tmp, "--yes")
        self.assertEqual(rc, 2)
        self.assertIn("source of truth", err)

    def test_sync_unknown_tool_is_error(self):
        self.repo(source=True)
        rc, _, err = self.run_cli("sync", self.tmp, "--tools", "vim")
        self.assertEqual(rc, 2)
        self.assertIn("unknown", err)

    def test_custom_source(self):
        self.write("RULES.md", "# my rules\n")
        rc, out, _ = self.run_cli("sync", self.tmp, "--yes",
                                  "--source", "RULES.md")
        self.assertIn("# my rules", self.read(".github/copilot-instructions.md"))

    def test_sync_then_audit_score_improves(self):
        self.repo(source=True)
        before = ad.audit_repo(self.tmp)["score"]
        self.run_cli("sync", self.tmp, "--yes")
        after = ad.audit_repo(self.tmp)["score"]
        self.assertEqual(after, 85)   # 40 + 20 + 15 + 10
        self.assertGreater(after, before)


# ---------------------------------------------------------------------------
# drift (the CI gate)
# ---------------------------------------------------------------------------

class TestDrift(Base):

    def test_clean_after_sync(self):
        self.repo(source=True)
        self.run_cli("sync", self.tmp, "--yes")
        rc, out, _ = self.run_cli("drift", self.tmp)
        self.assertEqual(rc, 0)
        self.assertIn("CLEAN", out)

    def test_drift_detects_stale_copy(self):
        self.repo(source=True)
        self.run_cli("sync", self.tmp, "--yes")
        # source edited after the copy was made
        self.write("AGENTS.md", SOURCE + "\n- new rule\n")
        rc, out, _ = self.run_cli("drift", self.tmp)
        self.assertEqual(rc, 1)
        self.assertIn("DRIFT", out)
        self.assertIn("stale", out)

    def test_drift_detects_edited_shim(self):
        self.repo(source=True)
        self.run_cli("sync", self.tmp, "--yes")
        self.write("CLAUDE.md", ad.MANAGED_MARKER + ": hacked\n\n@AGENTS.md\n")
        rc, out, _ = self.run_cli("drift", self.tmp)
        self.assertEqual(rc, 1)
        self.assertIn("shim", out)

    def test_drift_ignores_handmade_shim(self):
        self.repo(source=True, claude="shim")
        # hand-made thin shim: not managed, not drift's business
        self.write("CLAUDE.md", "@AGENTS.md\n")
        rc, out, _ = self.run_cli("drift", self.tmp, "--tools", "claude")
        # nothing managed at all -> fail with a hint
        self.assertEqual(rc, 1)
        self.assertIn("nothing is managed", out)

    def test_drift_requires_files(self):
        self.repo(source=True)
        self.run_cli("sync", self.tmp, "--yes")
        os.remove(os.path.join(self.tmp, "CLAUDE.md"))
        rc, out, _ = self.run_cli("drift", self.tmp, "--require", "claude")
        self.assertEqual(rc, 1)
        self.assertIn("missing", out)

    def test_drift_nothing_managed_fails(self):
        self.repo(source=True)
        rc, out, _ = self.run_cli("drift", self.tmp)
        self.assertEqual(rc, 1)
        self.assertIn("nothing is managed", out)

    def test_drift_ci_workflow_pattern(self):
        # the advertised CI pattern: sync --yes && drift --require
        self.repo(source=True)
        self.run_cli("sync", self.tmp, "--yes")
        rc, _, _ = self.run_cli("drift", self.tmp,
                                "--require", "claude,copilot")
        self.assertEqual(rc, 0)

    def test_drift_unknown_tool_is_error(self):
        self.repo(source=True)
        rc, _, err = self.run_cli("drift", self.tmp, "--tools", "emacs")
        self.assertEqual(rc, 2)


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------

class TestRender(Base):

    def test_render_contains_all_sections(self):
        self.repo(source=True, claude="fat", copilot="stale",
                  cursorrules=True)
        rec = ad.audit_repo(self.tmp)
        out = ad.render_audit(rec, ad.Palette(False))
        self.assertIn("AGENTS.md", out)
        self.assertIn("fat duplicate", out)
        self.assertIn("stale", out)
        self.assertIn("legacy", out)
        self.assertIn("score: 40/100", out)
        self.assertIn("next:", out)

    def test_render_healthy_repo(self):
        self.repo(source=True, claude="shim", copilot="sync")
        rec = ad.audit_repo(self.tmp)
        out = ad.render_audit(rec, ad.Palette(False))
        self.assertIn("thin @AGENTS.md shim", out)
        self.assertIn("in sync", out)


if __name__ == "__main__":
    unittest.main()
