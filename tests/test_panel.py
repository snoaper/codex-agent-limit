import http.client
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "plugins/agent-limit/skills/agent-limit/scripts"
)
sys.path.insert(0, str(SCRIPTS))
from codex_agent_limit.config import Project
from codex_agent_limit.panel import Panel


class PanelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = Project.load(self.root)
        self.server = Panel(self.project)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        thread.start()
        self.addCleanup(self.server.shutdown)

    def request(self, body=None, path=None, **headers):
        conn = http.client.HTTPConnection(self.server.host, timeout=3)
        try:
            defaults = {
                "Origin": "http://" + self.server.host,
                "Content-Type": "application/json",
            }
            conn.request(
                "GET" if body is None else "POST",
                path or self.server.route,
                body,
                defaults | headers,
            )
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_panel_scope(self):
        self.assertEqual(self.request(path="/")[0], 404)
        self.assertEqual(self.request(Host="other.example")[0], 404)
        self.assertIn(b"Limit agents per thread", self.request()[1])
        for options in (
            {"Host": "wrong"},
            {"Origin": "null"},
            {"Content-Type": "text/plain"},
            {"path": "/"},
        ):
            self.assertEqual(self.request('{"limit":7}', **options)[0], 403)
        self.assertFalse(self.project.path.exists())

    def test_save_once(self):
        self.assertEqual(self.request('{"limit":128}')[0], 200)
        self.assertEqual(self.request('{"limit":6}')[0], 403)
        self.assertEqual(Project.load(self.root).limit, 128)

    def test_cancel(self):
        self.assertEqual(self.request('{"cancel":true}')[0], 200)
        self.assertFalse(self.project.path.exists())

    def test_invalid_post(self):
        for body in (
            "{}",
            "[1]",
            '{"limit":3}',
            '{"limit":4.0}',
            '{"limit":true}',
            '{"limit":200}',
            "x" * 150,
        ):
            self.assertIn(self.request(body)[0], (400, 409))
        self.assertFalse(self.project.path.exists())

    def test_stale_save(self):
        self.project.save(32)
        self.assertEqual(self.request('{"limit":null}')[0], 409)
        self.assertEqual(Project.load(self.root).limit, 32)
