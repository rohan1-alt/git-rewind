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
from .core import Repo, RewindError, ago
from .studio import inspect

LOCK = threading.Lock()


def status(repo):
    # -z keeps spaces and newlines intact. A rename has a second path.
    records = iter(repo._run(["status", "--porcelain=v1", "-z", "-uall"]).stdout.split("\0"))
    counts = {"staged": 0, "edited": 0, "new": 0}
    for row in records:
        if not row:
            continue
        if row.startswith("??"):
            counts["new"] += 1
            continue
        counts["staged"] += row[0] != " "
        counts["edited"] += row[1] != " "
        if any(c in "RC" for c in row[:2]):
            next(records, None)
    return counts


def context(repo):
    return {"branch": repo.branch(), "head": repo.head()}


def state(repo):
    current = context(repo)
    entries = repo.timeline(15)
    steps = [{"i": i, "sha": e["sha"], "text": e["text"], "ago": ago(e["time"]),
              "target": entries[i + 1]["sha"], "destination": entries[i + 1]["text"]}
             for i, e in enumerate(entries[:-1])]
    points = [{"ref": p["ref"], "snap": p["snap"], "target": p["head"],
               "text": p["reason"], "ago": ago(p["time"])}
              for p in repo.points() if p["branch"] == current["branch"] and p["head"] != "none"]
    counts = status(repo)
    return dict(current, name=os.path.basename(repo.top), busy=repo.operation_in_progress(),
                counts=counts, dirty=any(counts.values()), steps=steps, points=points)


def selection(repo, body):
    current = context(repo)
    if not current["head"] or not current["branch"] or body.get("context") != current:
        raise RewindError("Select a branch with a commit and refresh the window.")
    if "ref" in body:
        for p in repo.points():
            if (p["ref"] == body["ref"] and p["snap"] == body.get("snap")
                    and p["branch"] == current["branch"] and p["head"] != "none"):
                return p
    else:
        entries = repo.timeline(15)
        i = body.get("i")
        if (type(i) is int and 0 <= i < len(entries) - 1
                and entries[0]["sha"] == current["head"]
                and entries[i]["sha"] == body.get("sha")
                and entries[i + 1]["sha"] == body.get("target")):
            return entries[i]
    raise RewindError("History changed. Refresh and review the destination again.")


def preview(repo, body):
    item = selection(repo, body)
    head = body["context"]["head"]
    target = item.get("head", body.get("target"))
    tree = item.get("snap", target)
    # Show changes in the direction they will be applied, including snapshot files.
    files = repo.git("diff", "--no-ext-diff", "--stat=70,40,6", head, tree, "--")
    removed, restored = map(int, repo.git("rev-list", "--left-right", "--count",
                                         head + "..." + target).split())
    commits = repo.git("log", "-8", "--left-right", "--format=%m %h %s",
                       head + "..." + target, "--")
    return {"files": files, "removed": removed, "restored": restored, "commits": commits,
            "pushed": repo.pushed(head)[:2] if removed else []}


def act(repo, path, body):
    if not isinstance(body, dict):
        raise RewindError("Expected a JSON object.")
    if path == "/api/preview":
        return preview(repo, body)
    if repo.operation_in_progress():
        raise RewindError("Finish the current Git operation first.")
    if path == "/api/snapshot":
        current = context(repo)
        if body.get("context") != current or not all(current.values()):
            raise RewindError("Refresh and check your branch before saving.")
        label = body.get("label", "")
        if not isinstance(label, str) or len(label) > 80 or (label and not label.isprintable()):
            raise RewindError("Use a single line of up to 80 characters.")
        repo.snapshot(label.strip() or "Manual snapshot")
        return "Restore point saved."
    if path in ("/api/undo", "/api/redo"):
        item = selection(repo, body)
        if repo.is_dirty():
            raise RewindError("Commit or stash your changes before moving the branch.")
        expected = (body["context"]["branch"], body["context"]["head"])
        if path == "/api/undo" and "ref" not in item:
            repo.undo_to(item["text"], body["target"], expected=expected)
            return "Rewound. Open Restore points to go back."
        if path == "/api/redo" and "ref" in item:
            repo.restore_point(item, expected)
            return "Restore point applied."
    raise RewindError("Unknown action.")


def make_server(repo, projects=None):
    roots = [repo.top] + [os.path.abspath(p) for p in projects or []]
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
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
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

        def project(self):
            index = self.headers.get("X-Project", "0")
            if index not in {str(i) for i in range(len(roots))}:
                raise RewindError("Choose a registered project.")
            return Repo(roots[int(index)])

        def do_GET(self):
            if not self.guard():
                return
            u = urlparse(self.path)
            if u.path == "/" and parse_qs(u.query).get("t") == [token]:
                return self.send(200, PAGE.replace("__TOKEN__", token), "text/html")
            if u.path == "/api/state" and self.authed():
                try:
                    with LOCK:
                        result = state(self.project())
                    return self.send(200, json.dumps(result))
                except (RewindError, OSError) as err:
                    return self.send(400, json.dumps({"error": str(err)}))
            if u.path != "/api/state":
                self.send(404, json.dumps({"error": "Not found"}))

        def do_POST(self):
            if not (self.guard() and self.authed()):
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 <= n <= 10000:
                    raise RewindError("Invalid request length.")
                body = json.loads(self.rfile.read(min(n, 10000)) or b"{}")
                selected = self.project()
                path = urlparse(self.path).path
                if path == "/api/inspect" and isinstance(body, dict):
                    msg = inspect(selected, body, roots)
                else:
                    with LOCK:
                        msg = act(selected, path, body)
                self.send(200, json.dumps(msg if isinstance(msg, dict) else {"message": msg}))
            except (RewindError, OSError) as err:
                self.send(400, json.dumps({"error": str(err)}))
            except ValueError:
                self.send(400, json.dumps({"error": "Bad request"}))

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler), token


def open_window(url, widget=False):
    """Prefer a chromeless app window (Edge/Chrome) so it feels like a pop-up."""
    pf = [os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")]
    cands = [shutil.which(n) for n in ("msedge", "chrome", "google-chrome", "chromium")]
    cands += [os.path.join(b, r) for b in pf if b for r in
              (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")]
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for exe in cands:
        if exe and os.path.exists(exe):
            try:
                size = "440,740" if widget else "1000,740"
                subprocess.Popen([exe, "--app=" + url, "--window-size=" + size])
                return
            except OSError:
                continue
    webbrowser.open(url)


def serve(repo, open_browser=True, widget=False, projects=None):
    httpd, token = make_server(repo, projects)
    url = "http://127.0.0.1:%d/?t=%s" % (httpd.server_address[1], token)
    if widget:
        url += "&widget=1"
    print("  git rewind is running at " + url)
    print("  Press Ctrl+C here to close it.")
    if open_browser:
        open_window(url, widget)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Closed.")
    finally:
        httpd.server_close()
