import http.client
import json
import re
import subprocess
import tempfile
import threading
import unittest

from git_rewind.core import Repo
from git_rewind.webui import make_server


def sh(cwd, *a):
    return subprocess.run(["git"] + list(a), cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class WebUITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.d = self.tmp.name
        sh(d, "init", "-q", "-b", "main"); sh(d, "config", "user.email", "t@t.t"); sh(d, "config", "user.name", "T")
        for n in ("one", "two", "three"):
            open(d + "/f.txt", "w").write(n); sh(d, "add", "-A"); sh(d, "commit", "-qm", n)
        self.httpd, self.token = make_server(Repo(d))
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown(); self.httpd.server_close(); self.tmp.cleanup()

    def call(self, method, path, body=None, token="ok", host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Host": host or "127.0.0.1:%d" % self.port}
        if token:
            h["X-Token"] = self.token if token == "ok" else token
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); data = r.read().decode()
        return r.status, data

    def test_page_needs_token_and_contains_it(self):
        self.assertEqual(self.call("GET", "/", token=None)[0], 404)
        code, html = self.call("GET", "/?t=" + self.token, token=None)
        self.assertEqual(code, 200)
        self.assertIn(self.token, html)
        self.assertNotIn("__TOKEN__", html)

    def test_api_rejects_missing_token_and_foreign_host(self):
        self.assertEqual(self.call("GET", "/api/state", token=None)[0], 403)
        self.assertEqual(self.call("POST", "/api/undo", {}, token="wrong")[0], 403)
        self.assertEqual(self.call("GET", "/api/state", host="evil.example.com")[0], 403)

    def test_undo_then_redo_over_http(self):
        code, data = self.call("GET", "/api/state")
        st = json.loads(data)
        self.assertEqual(code, 200)
        self.assertEqual(st["branch"], "main")
        step = st["steps"][0]
        self.assertEqual(self.call("POST", "/api/undo", {"i": 0, "sha": "0" * 40})[0], 400)  # stale history
        self.assertEqual(self.call("POST", "/api/undo", {"i": 0, "sha": step["sha"]})[0], 200)
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "two")
        self.assertEqual(self.call("POST", "/api/redo", {})[0], 200)
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "three")


if __name__ == "__main__":
    unittest.main()
