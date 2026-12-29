import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "plugins/agent-limit/skills/agent-limit/scripts/agent_limit.py"
)


class CliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "project with spaces"
        self.project.mkdir()

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--project", str(self.project), *args],
            capture_output=True,
            text=True,
            timeout=5,
        )

    def test_show_set_reset(self):
        self.assertIn("inherited", self.invoke("--show").stdout)
        self.assertFalse((self.project / ".codex").exists())
        self.assertEqual(self.invoke("--set", "128").returncode, 0)
        self.assertIn("subagents: 128", self.invoke("--show").stdout)
        self.assertEqual(self.invoke("--reset").returncode, 0)
        self.assertIn("inherited", self.invoke("--show").stdout)

    def test_bad_arguments(self):
        for args in (
            ["--set", "129"],
            ["--set", "5"],
            ["--set", "6.1"],
            ["--show", "--reset"],
        ):
            self.assertNotEqual(self.invoke(*args).returncode, 0)
        self.assertFalse((self.project / ".codex").exists())

    def test_invalid_file(self):
        target = self.project / ".codex/config.toml"
        target.parent.mkdir()
        target.write_text("[not a table")
        result = self.invoke("--set", "7")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(target.read_text(), "[not a table")
