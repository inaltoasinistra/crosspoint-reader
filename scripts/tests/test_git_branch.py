import runpy
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[2]


class TestGitBranch(unittest.TestCase):
    @patch("configparser.ConfigParser.get", return_value="2.1.0")
    @patch("subprocess.check_output")
    def test_release_revision(self, git: MagicMock, _version: MagicMock) -> None:
        for branch, suffix in (
            ("2.1.0/2/generated-covers", "/2"),
            ("2.1.0/0/rebases", "/0"),
            ("2.1.0/12/dayglyph-clock", "/12"),
            ("2.1.0/generated-covers/2", None),
            ("2.0.0/2/generated-covers", None),
            ("2.1.0/dev/feature", None),
            ("HEAD", None),
            ("master", None),
        ):
            with self.subTest(branch=branch):
                git.return_value = branch
                env = MagicMock()
                env.__getitem__.side_effect = {"PIOENV": "gh_release", "PROJECT_DIR": str(ROOT)}.__getitem__
                runpy.run_path(str(ROOT / "scripts/git_branch.py"), {"Import": MagicMock(), "env": env})
                if suffix is None:
                    env.AddBuildMiddleware.assert_not_called()
                    continue
                env.AddBuildMiddleware.assert_called_once()
                middleware = env.AddBuildMiddleware.call_args.args[0]
                node = MagicMock()
                node.name = "OtaUpdater.cpp"
                self.assertIs(middleware(env, node), node)
                env.Clone.assert_not_called()
                node.name = "AboutActivity.cpp"
                middleware(env, node)
                env.Clone.return_value.Append.assert_called_once_with(
                    CPPDEFINES=[("CROSSPOINT_ABOUT_VERSION", f'\\"2.1.0{suffix}\\"')]
                )
