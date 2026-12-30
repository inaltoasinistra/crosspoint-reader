import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import tomlkit


ROOT = Path(__file__).resolve().parents[1]


class TestRebaseStack(unittest.TestCase):
    repo: Path
    metadata: Path
    base: str
    lock: str
    env: dict[str, str]

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_EDITOR="true",
                        GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.org",
                        GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.org")
        self.repo = directory / "firmware"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.change("base", "base")
        self.base = self.change("README.md", "original")
        self.git("tag", "2.0.0", self.base)
        self.git("switch", "-c", "lock", self.base)
        self.lock = self.change("lock", "lock")
        self.git("switch", "-c", "clock")
        self.change("clock", "clock")
        self.git("switch", "-c", "tools", self.base)
        self.git("worktree", "add", str(directory / "source"), "clock")
        self.metadata = self.repo / "rebases"
        self.metadata.mkdir()
        shutil.copy(ROOT / "rebase_stack.py", self.metadata)
        self.git("add", "rebases")
        manifest = {
            "build": {"required_first": ["rebases", "serial-harness", "fork-readme"], "features": ["lock", "clock"]},
            "features": {
                "rebases": {"source": "tools", "old_parent": self.base},
                "serial-harness": {"source": "serial", "parent_branch": "tools"},
                "fork-readme": {"source": "readme", "parent_branch": "serial"},
                "lock": {"source": "lock", "old_parent": self.base},
                "clock": {"source": "clock", "old_parent": self.lock},
            },
        }
        self.change("rebases/manifest.toml", tomlkit.dumps(manifest))
        self.git("switch", "-c", "serial")
        self.change("serial", "serial")
        self.git("switch", "-c", "readme")
        self.git("mv", "README.md", "README.upstream.md")
        self.git("commit", "-m", "preserve original README")
        self.change("README.md", "[Original](README.upstream.md)")
        self.git("switch", "tools")

    def git(self, *args: str, directory: Path | None = None) -> str:
        return subprocess.check_output(["git", "-C", directory or self.repo, *args],
                                       stderr=subprocess.PIPE, text=True, env=self.env).strip()

    def change(self, file: str, text: str, directory: Path | None = None) -> str:
        workspace = directory or self.repo
        (workspace / file).write_text(text)
        self.git("add", file, directory=workspace)
        self.git("commit", "-m", text, directory=workspace)
        return self.git("rev-parse", "HEAD", directory=workspace)

    def tool(self, *args: str, success: bool = True) -> str:
        result = subprocess.run([sys.executable, self.metadata / "rebase_stack.py", *args],
                                capture_output=True, text=True, env=self.env)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, success, output)
        return output

    def run_record(self, revision: str = "0") -> dict:
        return tomlkit.parse((self.repo / ".git/rebase-stack/2.0.0" / (revision + ".toml")).read_text()).unwrap()

    def test_revision_preflight(self) -> None:
        self.assertIn("2.0.0/0/clock", self.tool("plan", "2.0.0"))
        self.git("branch", "2.0.0/0/clock")
        self.tool("start", "2.0.0", "--revision", "0", success=False)
        self.git("update-ref", "refs/remotes/my/2.0.0/1/lock", self.base)
        self.assertIn("Revision: 2", self.tool("plan", "2.0.0"))
        records = self.repo / ".git/rebase-stack/2.0.0"
        records.mkdir(parents=True)
        (records / "2.toml").touch()
        self.assertIn("Revision: 3", self.tool("plan", "2.0.0"))
        (self.repo.parent / "worktree/firmware/stack-2.0.0-3").mkdir(parents=True)
        self.assertIn("2.0.0/4/clock", self.tool("plan", "2.0.0"))
        self.tool("start", "2.0.0", "--revision", "5", success=False)
        self.assertFalse(self.git("branch", "--list", "2.0.0/*/rebases"))

    def test_reject_prefix(self) -> None:
        self.git("branch", "2.0.0/0")
        self.assertIn("2.0.0/0", self.tool("start", "2.0.0", success=False))
        self.assertFalse((self.repo / ".git/rebase-stack").exists())

    def test_tag_and_old_branches_coexist(self) -> None:
        self.git("tag", "v2.0.0/0", self.base)
        self.git("branch", "2.0.0/clock", self.base)
        self.tool("start", "2.0.0", "--revision", "0")
        self.assertEqual(self.git("rev-parse", "refs/tags/v2.0.0/0"), self.base)
        self.assertEqual(self.git("rev-parse", "refs/heads/2.0.0/clock"), self.base)
        self.assertEqual(self.git("show", "2.0.0/0/clock:clock"), "clock")

    def test_remote_prefix(self) -> None:
        self.git("update-ref", "refs/remotes/my/2.0.0/0", self.base)
        self.assertIn("2.0.0/0", self.tool("start", "2.0.0", success=False))
        self.assertFalse((self.repo / ".git/rebase-stack").exists())

    def test_invalid_arguments(self) -> None:
        self.tool("plan", "2.0.0-cl-dg-gc.3", "--base", "main", success=False)
        self.tool("plan", "2.0.0", "--qualified", success=False)
        self.tool("plan", "2.0.0", "--revision", "-1", success=False)
        self.tool("resume", "2.0.0", success=False)

    def test_partial_stack(self) -> None:
        path = self.metadata / "manifest.toml"
        manifest = tomlkit.parse(path.read_text())
        manifest["build"]["features"] = ["clock"]
        path.write_text(tomlkit.dumps(manifest))
        self.assertIn("full stack", self.tool("start", "2.0.0", success=False))

    def test_tooling_first(self) -> None:
        self.tool("start", "2.0.0")
        run = self.run_record()
        self.assertEqual(run["steps"][1]["old_parent"], self.git("rev-parse", "tools"))
        self.assertEqual(self.git("diff", "--name-only", self.base, "2.0.0/0/rebases").splitlines(),
                         ["rebases/manifest.toml", "rebases/rebase_stack.py"])
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.metadata = Path(run["workspace"]) / "rebases"
        self.tool("note", "2.0.0", "--revision", "0", "rebases", "--trigger", "fixture", "--decision", "keep",
                  "--verification", "read")
        self.assertEqual(self.run_record()["decisions"][0]["feature"], "rebases")

    def test_reject_mixed_tooling(self) -> None:
        self.change("cover.cpp", "optional covers")
        self.assertIn("rebases must", self.tool("start", "2.0.0", success=False))

    def test_require_common_order(self) -> None:
        path = self.metadata / "manifest.toml"
        manifest = tomlkit.parse(path.read_text())
        manifest["build"]["required_first"] = ["serial-harness", "rebases", "fork-readme"]
        path.write_text(tomlkit.dumps(manifest))
        self.assertIn("required_first", self.tool("start", "2.0.0", success=False))

    def test_pinned_source(self) -> None:
        self.git("switch", "--detach")
        path = self.metadata / "manifest.toml"
        manifest = tomlkit.parse(path.read_text())
        manifest["features"]["clock"]["source"] = self.git("rev-parse", "clock")
        path.write_text(tomlkit.dumps(manifest))
        self.change("clock", "unselected revision", self.repo.parent / "source")
        self.tool("start", "2.0.0")
        self.assertEqual(self.git("show", "2.0.0/0/clock:clock"), "clock")

    def test_release_manifest(self) -> None:
        manifest = tomlkit.parse((ROOT / "manifest.toml").read_text())
        self.assertEqual(manifest["build"]["required_first"], ["rebases", "serial-harness", "fork-readme"])
        self.assertEqual(manifest["build"]["features"],
                         ["controls-lock-2", "dayglyph-clock", "generated-covers"])
        self.assertNotIn("profiles", manifest)
        self.assertNotIn("controls-lock-1", manifest["features"])

    def test_common_readme(self) -> None:
        """A renamed upstream README follows upstream edits without pulling in the old feature stack."""
        upstream = self.repo.parent / "upstream"
        self.git("worktree", "add", str(upstream), "main")
        self.change("README.md", "new upstream instructions", upstream)
        for revision in ("0", "1"):
            with self.subTest(revision=revision):
                self.tool("start", "2.0.0", "--base", "main")
                run = self.run_record(revision)
                workspace = Path(run["workspace"])
                steps = [step["name"] for step in run["steps"]]
                self.assertEqual(steps[:3], ["rebases", "serial-harness", "fork-readme"])
                self.assertEqual(steps[3:], ["lock", "clock"])
                self.assertEqual([step["branch"] for step in run["steps"]],
                                 [f"2.0.0/{revision}/{name}" for name in steps])
                common = f"2.0.0/{revision}/fork-readme"
                self.assertEqual(self.git("ls-tree", "--name-only", common, "clock", "lock"), "")
                self.assertEqual((workspace / "README.md").read_text(), "[Original](README.upstream.md)")
                self.assertEqual((workspace / "README.upstream.md").read_text(), "new upstream instructions")
                self.assertTrue((workspace / "clock").exists())
                self.assertTrue((workspace / "serial").exists())

    def test_readme_requires_its_own_commits(self) -> None:
        """Do not silently skip an empty README branch or replay unrelated firmware into the README layer."""
        original = self.git("rev-parse", "readme")
        self.git("branch", "-f", "readme", "serial")
        for scenario in ("empty", "mixed"):
            with self.subTest(scenario=scenario):
                if scenario == "mixed":
                    self.git("switch", "-C", "readme", original)
                    self.change("cover.cpp", "optional covers")
                self.assertIn("fork-readme", self.tool("start", "2.0.0", success=False))
                self.assertFalse((self.repo / ".git/rebase-stack/2.0.0").exists())

    def test_promote_and_reuse(self) -> None:
        self.tool("start", "2.0.0")
        run = self.run_record()
        workspace = Path(run["workspace"])
        files = self.git("ls-tree", "--name-only", "2.0.0/0/clock").splitlines()
        self.assertEqual(files, ["README.md", "README.upstream.md", "base", "clock", "lock", "rebases", "serial"])
        self.tool("accept", "2.0.0", "--revision", "0", success=False)
        tip = self.change("clock", "fixed clock", workspace)
        self.tool("tested", "2.0.0", "--revision", "0", "--binary", str(workspace / "clock"),
                  "--board", "fixture", "--result", "fixture passed", "--tested-commit", tip)
        self.assertEqual(self.run_record()["status"], "tested")
        self.assertIn("checkout of 2.0.0/0/rebases", self.tool("accept", "2.0.0", "--revision", "0", success=False))
        self.git("switch", "2.0.0/0/rebases")
        self.tool("accept", "2.0.0", "--revision", "0")
        self.assertEqual(self.run_record()["status"], "accepted")
        manifest = tomlkit.parse((self.metadata / "manifest.toml").read_text())
        self.assertEqual(manifest["features"]["clock"]["source"], "2.0.0/0/clock")
        self.assertEqual(manifest["features"]["clock"]["old_parent"], self.git("rev-parse", "2.0.0/0/lock"))
        self.assertNotIn("parent_branch", manifest["features"]["serial-harness"])
        self.git("commit", "-am", "promote")
        self.tool("start", "2.1.0", "--base", self.base)
        files = self.git("ls-tree", "--name-only", "2.1.0/0/clock").splitlines()
        self.assertEqual(files, ["README.md", "README.upstream.md", "base", "clock", "lock", "rebases", "serial"])
        self.assertEqual(self.git("show", "2.1.0/0/clock:clock"), "fixed clock")

    def test_interrupted_accept(self) -> None:
        """Only the exact promoted manifest may survive an interruption between the two saves."""
        self.tool("start", "2.0.0")
        run = self.run_record()
        self.tool("tested", "2.0.0", "--revision", "0", "--binary", str(Path(run["workspace"]) / "serial"),
                  "--board", "fixture", "--result", "passed", "--tested-commit", run["steps"][-1]["tip"])
        record = self.repo / ".git/rebase-stack/2.0.0/0.toml"
        tested = record.read_bytes()
        self.git("switch", "2.0.0/0/rebases")
        self.tool("accept", "2.0.0", "--revision", "0")
        record.write_bytes(tested)
        path = self.metadata / "manifest.toml"
        promoted = path.read_text()
        path.write_text(promoted + "# local edit\n")
        self.tool("accept", "2.0.0", "--revision", "0", success=False)
        path.write_text(promoted)
        self.tool("accept", "2.0.0", "--revision", "0")
        self.assertEqual(self.run_record()["status"], "accepted")

    def test_preflight(self) -> None:
        self.tool("start", "2.0.0", "daily", success=False)
        (self.repo.parent / "source/clock").write_text("uncommitted")
        self.assertIn("Uncommitted", self.tool("plan", "2.0.0"))
        self.assertIn("Uncommitted", self.tool("start", "2.0.0", success=False))
        self.tool("start", "2.0.0", "--allow-untracked", success=False)
        self.assertFalse((self.repo / ".git/rebase-stack/2.0.0").exists())
        self.assertFalse(self.git("branch", "--list", "2.0.0/*"))

    def test_untracked_source_notes(self) -> None:
        note = self.repo.parent / "source/private-note"
        note.write_text("not part of the firmware")
        self.tool("start", "2.0.0", success=False)
        self.tool("start", "2.0.0", "--allow-untracked")
        files = self.git("ls-tree", "--name-only", "2.0.0/0/clock").splitlines()
        self.assertNotIn(note.name, files)
        self.assertTrue(note.exists())

    def test_bad_boundary(self) -> None:
        self.git("switch", "--detach")
        manifest_path = self.metadata / "manifest.toml"
        manifest = tomlkit.parse(manifest_path.read_text())
        manifest["features"]["clock"]["old_parent"] = self.git("rev-parse", "serial")
        manifest_path.write_text(tomlkit.dumps(manifest))
        self.tool("start", "2.0.0", success=False)
        self.assertFalse(self.git("branch", "--list", "2.0.0/*"))

    def test_empty_range(self) -> None:
        self.git("switch", "--detach")
        manifest_path = self.metadata / "manifest.toml"
        manifest = tomlkit.parse(manifest_path.read_text())
        manifest["features"]["clock"]["old_parent"] = self.git("rev-parse", "clock")
        manifest_path.write_text(tomlkit.dumps(manifest))
        self.tool("start", "2.0.0")
        self.assertEqual(self.git("rev-parse", "2.0.0/0/clock"), self.git("rev-parse", "2.0.0/0/lock"))

    def test_resume_conflict(self) -> None:
        upstream = self.repo.parent / "upstream"
        self.git("worktree", "add", str(upstream), "main")
        self.change("clock", "upstream", upstream)
        self.tool("start", "2.0.0", "--base", "main", success=False)
        run = self.run_record()
        self.assertEqual(run["status"], "candidate")
        self.assertIn("tip", run["steps"][0])
        workspace = Path(run["workspace"])
        self.tool("note", "2.0.0", "--revision", "0", "clock", "--trigger", "both sides add clock",
                  "--decision", "combine both", "--verification", "read clock after replay")
        self.tool("resume", "2.0.0", "--revision", "0", success=False)
        (workspace / "clock").write_text("both")
        self.git("add", "clock", directory=workspace)
        self.git("rebase", "--continue", directory=workspace)
        self.tool("resume", "2.0.0", "--revision", "0")
        run = self.run_record()
        self.assertEqual(run["status"], "assembled")
        self.assertEqual(run["decisions"][0]["decision"], "combine both")
        self.assertEqual(self.git("show", "2.0.0/0/clock:clock"), "both")
        self.assertEqual(self.git("show", "clock:clock"), "clock")

    def test_reject_stale_tests(self) -> None:
        self.tool("start", "2.0.0")
        workspace = Path(self.run_record()["workspace"])
        self.tool("tested", "2.0.0", "--revision", "0", "--tested-commit", self.git("rev-parse", "2.0.0/0/clock"),
                  "--board", "fixture", "--binary", str(workspace / "clock"), "--result", "passed")
        self.change("clock", "changed after test", workspace)
        self.git("switch", "2.0.0/0/rebases")
        self.assertIn("Record passing device checks", self.tool("accept", "2.0.0", "--revision", "0", success=False))
        self.assertEqual(self.run_record()["status"], "tested")
