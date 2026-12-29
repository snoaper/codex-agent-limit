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
from codex_agent_limit.config import ConfigError, KEY, Project, current, edit, parse


class EditTests(unittest.TestCase):
    def test_every_integer(self):
        for value in range(6, 129):
            raw = edit(b"", value)
            self.assertEqual(tomllib.loads(raw.decode()), {"agents": {KEY: value}})
            self.assertEqual(raw, edit(raw, value))
            self.assertIsNone(current(parse(edit(raw, None))))

    def test_invalid_values(self):
        for value in (False, True, 6.0, 0, 5, 129, -8, "10", {}, []):
            with self.subTest(value=value), self.assertRaises(ConfigError):
                edit(b"", value)

    def test_bad_input_is_rejected(self):
        for raw in (
            b"\xff",
            b"agents=2",
            b"x=",
            b"[agents]\nmax_threads=true",
            b"[agents]\nmax_threads=0",
            f"agents.max_threads=6\nagents.{KEY}=10".encode(),
        ):
            with self.subTest(raw=raw), self.assertRaises(ConfigError):
                edit(raw, 8)

    def test_preserve_format_and_other_tables(self):
        prefix = b"# Example\r\n[agents] # agents\r\n  max_threads = "
        suffix = b" # saved limit\r\n[other]\r\nmax_threads=18\r\n"
        original = prefix + b"1_8" + suffix
        self.assertEqual(edit(original, 20), prefix + b"20" + suffix)
        self.assertEqual(
            edit(original, None), prefix.split(b"  max_threads")[0] + b"  " + suffix[1:]
        )

    def test_dotted_and_quoted(self):
        for raw in (
            b"agents.max_threads = 9",
            b'["agents"]\n"max_threads"=9',
            b"'agents' . 'max_threads' = 9",
            b"agents.max_depth=2",
        ):
            result = edit(raw, 77)
            self.assertEqual(current(parse(result)), 77)
            self.assertIsNone(current(parse(edit(result, None))))

    def test_ignore_multiline_example(self):
        doc = b'doc="""\n[agents]\nmax_threads = 20\n"""\n'
        self.assertTrue(edit(doc, 100).startswith(doc))
        original = doc + b"[agents]\nmax_threads = 20"
        self.assertEqual(edit(original, 31), doc + b"[agents]\nmax_threads = 31")

    def test_append_after_child_or_other_table(self):
        for raw in (
            b'model="example"',
            b'[agents.foo]\ndescription="example"',
            b"[agents]",
            b"[agents]\n[other]",
        ):
            self.assertEqual(current(parse(edit(raw, 10))), 10)

    def test_inline_table_safe_failure(self):
        with self.assertRaises(ConfigError):
            edit(b"agents = { max_threads = 10 }", 12)


class FileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.path = self.root / ".codex/config.toml"

    def test_read_and_noop_reset_create_nothing(self):
        self.assertFalse(Project.load(self.root).save(None))
        self.assertFalse(self.path.parent.exists())

    def test_stale_editor(self):
        p = Project.load(self.root)
        p.save(80)
        with self.assertRaises(ConfigError):
            p.save(40)
        self.assertEqual(Project.load(self.root).limit, 80)

    def test_global_path(self):
        with patch.dict(os.environ, CODEX_HOME=str(self.path.parent)):
            with self.assertRaises(ConfigError):
                Project.load(self.root)

    def test_projects_are_independent(self):
        other = self.root / "second"
        other.mkdir()
        Project.load(other).save(80)
        Project.load(self.root).save(23)
        Project.load(self.root).save(None)
        self.assertEqual(Project.load(other).limit, 80)

    def test_concurrent_lock(self):
        self.path.parent.mkdir()
        (self.path.parent / ".agent-limit.lock").touch()
        with self.assertRaises(ConfigError):
            Project.load(self.root).save(80)
        self.assertFalse(self.path.exists())

    @unittest.skipIf(os.name == "nt", "POSIX symlink test")
    def test_directory_and_file_symlinks(self):
        outside = self.root / "elsewhere"
        outside.mkdir()
        self.path.parent.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ConfigError):
            Project.load(self.root)
        self.path.parent.unlink()
        self.path.parent.mkdir()
        self.path.symlink_to(outside / "config.toml")
        with self.assertRaises(ConfigError):
            Project.load(self.root)

    def test_failed_replace_preserves_original(self):
        Project.load(self.root).save(12)
        with patch("os.replace", side_effect=OSError("simulated")):
            with self.assertRaises(OSError):
                Project.load(self.root).save(15)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(Project.load(self.root).limit, 12)
