"""`git rewind ui`: a small local web app. Runs only on 127.0.0.1, guarded by a random token."""

import json
import os
import secrets
import shutil
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ._page import PAGE
from .core import RewindError, ago

LOCK = threading.Lock()


def state(repo):
    entries = repo.timeline(15)
    head = repo.head()
    steps = []
    for i, e in enumerate(entries[:-1]):
        target = entries[i + 1]["sha"]
        steps.append({"i": i, "sha": e["sha"], "text": e["text"], "ago": ago(e["time"]),
                      "removed": repo.commits_between(target, head)[:6],
                      "restored": repo.commits_between(head, target)[:3],
                      "stat": repo.git("diff", "--shortstat", target, head, check=False)})
    pts = repo.points()
    return {"branch": repo.branch() or "detached HEAD", "busy": repo.operation_in_progress(),
            "dirty": repo.is_dirty(), "steps": steps,
            "pushed": repo.pushed(head)[:2] if head else [],
            "latest_point": {"reason": pts[0]["reason"], "ago": ago(pts[0]["time"])} if pts else None}


def act(repo, path, body):
    if repo.operation_in_progress():
        raise RewindError("Finish or abort the rebase/merge in progress first.")
    if path == "/api/undo":
        entries = repo.timeline(15)
        i = body.get("i")
        if not isinstance(i, int) or not 0 <= i < len(entries) - 1 or entries[i]["sha"] != body.get("sha"):
            raise RewindError("Your history changed. Refresh and try again.")
        repo.undo_to(entries[i]["text"], entries[i + 1]["sha"], bool(body.get("hard")))
        return "Done. Changed your mind? Use Redo."
    if path == "/api/redo":
        pts = repo.points()
        if not pts:
            raise RewindError("There is no restore point yet.")
        repo.restore_point(pts[0])
        return "Restored. Everything is back as it was."
    if path == "/api/snapshot":
        repo.snapshot("manual snapshot")
        return "Saved a restore point of your branch and files."
    raise RewindError("Unknown action.")


def make_server(repo):
    token = secrets.token_urlsafe(16)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json"):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def guard(self):
            port = self.server.server_address[1]
            if self.headers.get("Host") not in ("127.0.0.1:%d" % port, "localhost:%d" % port):
                self.send(403, json.dumps({"error": "Forbidden"}))
                return False
            return True

        def authed(self):
            if self.headers.get("X-Token") != token:
                self.send(403, json.dumps({"error": "Forbidden"}))
                return False
            return True

        def do_GET(self):
            if not self.guard():
                return
            u = urlparse(self.path)
            if u.path == "/" and parse_qs(u.query).get("t") == [token]:
                return self.send(200, PAGE.replace("__TOKEN__", token), "text/html")
            if u.path == "/api/state" and self.authed():
                try:
                    with LOCK:
                        return self.send(200, json.dumps(state(repo)))
                except RewindError as err:
                    return self.send(400, json.dumps({"error": str(err)}))
            if u.path != "/api/state":
                self.send(404, json.dumps({"error": "Not found"}))

        def do_POST(self):
            if not (self.guard() and self.authed()):
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(min(n, 10000)) or b"{}")
                with LOCK:
                    msg = act(repo, urlparse(self.path).path, body)
                self.send(200, json.dumps({"message": msg}))
            except RewindError as err:
                self.send(400, json.dumps({"error": str(err)}))
            except ValueError:
                self.send(400, json.dumps({"error": "Bad request"}))

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler), token


def open_window(url):
    """Prefer a chromeless app window (Edge/Chrome) so it feels like a pop-up."""
    pf = [os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")]
    cands = [shutil.which(n) for n in ("msedge", "chrome", "google-chrome", "chromium")]
    cands += [os.path.join(b, r) for b in pf if b for r in
              (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")]
    for exe in cands:
        if exe and os.path.exists(exe):
            subprocess.Popen([exe, "--app=" + url, "--window-size=1000,700"])
            return
    webbrowser.open(url)


def serve(repo, open_browser=True):
    httpd, token = make_server(repo)
    url = "http://127.0.0.1:%d/?t=%s" % (httpd.server_address[1], token)
    print("  git rewind is running at " + url)
    print("  Press Ctrl+C here to close it.")
    if open_browser:
        open_window(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Closed.")
    finally:
        httpd.server_close()
