import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "plugins/agent-limit/skills/agent-limit/scripts"
)
sys.path.insert(0, str(SCRIPTS))
from codex_agent_limit.action import ACTION, edit_action, update_action
from codex_agent_limit.config import ConfigError


class ActionTests(unittest.TestCase):
    def test_new_action(self):
        raw = edit_action(b"", False)
        self.assertEqual(tomllib.loads(raw.decode())["actions"], [ACTION])
        self.assertEqual(edit_action(raw, False), raw)
        self.assertNotIn("actions", tomllib.loads(edit_action(raw, True).decode()))

    def test_other_actions_preserved(self):
        raw = b'version = 1\r\n[[actions]]\r\nname = "Run"\r\ncommand = "echo example"\r\n'
        result = edit_action(raw, False)
        self.assertTrue(result.startswith(raw))
        self.assertEqual(edit_action(result, True), raw)

    def test_conflicts(self):
        for raw in [
            b"version=2",
            b"bad=",
            b'version=1\n[[actions]]\nname="Agent Limit"',
        ]:
            with self.assertRaises(ConfigError):
                edit_action(raw, False)
        with self.assertRaises(ConfigError):
            edit_action(
                edit_action(b"", False).replace(b'icon = "run"', b'icon = "test"'), True
            )

    @patch("shutil.which", return_value="/bin/codex-agent-limit")
    def test_path(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = root / ".codex/environments/environment.toml"
            update_action(root, False)
            self.assertIn(b"Agent Limit", env.read_bytes())
            self.assertFalse((root / ".codex/config.toml").exists())
            update_action(root, True)
            self.assertNotIn(b"Agent Limit", env.read_bytes())

    @unittest.skipIf(os.name == "nt", "POSIX links")
    def test_linked_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".codex").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ConfigError):
                update_action(root, True)
