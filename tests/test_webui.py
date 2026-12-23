import http.client
import json
from pathlib import Path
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
            Path(d, "f.txt").write_text(n)
            sh(d, "add", "-A")
            sh(d, "commit", "-qm", n)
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
        step = self.payload(st)
        self.assertEqual(self.call("POST", "/api/undo", dict(step, sha="0" * 40))[0], 400)  # stale history
        self.assertEqual(self.call("POST", "/api/undo", step)[0], 200)
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "two")
        self.assertEqual(self.call("POST", "/api/redo", self.payload(self.state(), "points"))[0], 200)
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "three")


    def state(self):
        return json.loads(self.call("GET", "/api/state")[1])

    def payload(self, st, key="steps"):
        return dict(st[key][0], context={"branch": st["branch"], "head": st["head"]})

    def test_preview_and_stale_destination(self):
        step = self.payload(self.state())
        code, data = self.call("POST", "/api/preview", step)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["removed"], 1)
        self.assertIn("f.txt", data)
        self.assertFalse(self.state()["points"])
        self.assertEqual(self.call("POST", "/api/undo", dict(step, target=step["sha"]))[0], 400)
        sh(self.d, "switch", "-c", "feature")
        self.assertEqual(self.call("POST", "/api/undo", step)[0], 400)

    def test_dirty_and_staged_files_block_undo_even_with_hard(self):
        step = self.payload(self.state())
        path = Path(self.d, "f.txt")
        path.write_text("staged")
        sh(self.d, "add", ".")
        path.write_text("edit")
        Path(self.d, "new file").write_text("new")
        self.assertEqual(self.state()["counts"], {"staged": 1, "edited": 1, "new": 1})
        self.assertEqual(self.call("POST", "/api/undo", dict(step, hard=True))[0], 400)
        self.assertEqual(path.read_text(), "edit")
        self.assertEqual(sh(self.d, "show", ":f.txt"), "staged")

    def test_named_point_and_branch_filter(self):
        ctx = self.payload(self.state())["context"]
        path = Path(self.d, "note.txt")
        path.write_text("draft")
        self.assertEqual(self.call("POST", "/api/snapshot", {"context": ctx, "label": "WIP"})[0], 200)
        point = self.payload(self.state(), "points")
        self.assertEqual(point["text"], "WIP")
        self.assertIn("note.txt", self.call("POST", "/api/preview", point)[1])
        self.assertEqual(self.call("POST", "/api/redo", point)[0], 400)
        path.unlink()
        sh(self.d, "switch", "-c", "other")
        self.assertFalse(self.state()["points"])
        sh(self.d, "switch", "main")
        self.assertEqual(self.call("POST", "/api/redo", point)[0], 200)
        self.assertEqual(path.read_text(), "draft")

    def test_snapshot_from_nested_directory(self):
        nested = Path(self.d, "nested")
        nested.mkdir()
        (nested / "notes").write_text("work")
        repo = Repo(str(nested))
        repo.snapshot()
        self.assertEqual(repo.git("show", repo.points()[0]["snap"] + ":nested/notes"), "work")


if __name__ == "__main__":
    unittest.main()
