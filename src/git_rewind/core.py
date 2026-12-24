"""Core Git logic for git-rewind. Standard library only."""

import os
import re
import subprocess
import time
import tempfile

SNAPSHOT_NS = "refs/rewind/"
# Makes our own resets show up in the reflog as "rewind: ..." so we can label them.
REWIND_ENV = {"GIT_REFLOG_ACTION": "rewind"}
MAX_POINTS = 100  # oldest restore points are cleaned up automatically beyond this


class RewindError(Exception):
    """A problem we can explain to the user in one sentence."""


class Repo:
    def __init__(self, path="."):
        self.path = path
        out = self._run(["rev-parse", "--show-toplevel"], check=False)
        if out.returncode != 0:
            raise RewindError("This folder is not inside a Git repository.")
        self.top = out.stdout.rstrip("\r\n")

    # ---------- plumbing ----------
    def _run(self, args, env=None, check=True, cwd=None):
        full_env = dict(os.environ)
        if env:
            full_env.update(env)
        try:
            res = subprocess.run(
                ["git"] + list(args), cwd=cwd or self.path, env=full_env,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
        except FileNotFoundError:
            raise RewindError("Git is not installed or not on your PATH.")
        if check and res.returncode != 0:
            raise RewindError(res.stderr.strip() or "git %s failed" % args[0])
        return res

    def git(self, *args, **kw):
        return self._run(args, **kw).stdout.strip()

    def ok(self, *args):
        return self._run(args, check=False).returncode == 0

    # ---------- state ----------
    def head(self):
        out = self._run(["rev-parse", "--verify", "-q", "HEAD"], check=False)
        return out.stdout.strip() or None

    def branch(self):
        """Current branch name, or None when HEAD is detached."""
        out = self._run(["symbolic-ref", "-q", "HEAD"], check=False)
        return out.stdout.strip()[len("refs/heads/"):] or None

    def git_path(self, name):
        p = self.git("rev-parse", "--git-path", name)
        return p if os.path.isabs(p) else os.path.join(self.path, p)

    def operation_in_progress(self):
        checks = {
            "rebase-merge": "a rebase", "rebase-apply": "a rebase",
            "MERGE_HEAD": "a merge", "CHERRY_PICK_HEAD": "a cherry-pick",
            "REVERT_HEAD": "a revert",
        }
        for name, label in checks.items():
            if os.path.exists(self.git_path(name)):
                return label
        if self.git("ls-files", "-u", cwd=self.top):
            return "an unresolved conflict"
        return None

    def position(self):
        return self.branch(), self.head()

    def verify_position(self, expected):
        if expected != self.position() or self.operation_in_progress():
            raise RewindError("Git state changed. Review the branch and try again.")

    def check_ignored(self, *targets):
        """Never replace an ignored file that snapshots cannot capture."""
        ignored = self._run(["ls-files", "-z", "--others", "--ignored", "--exclude-standard"],
                            cwd=self.top).stdout
        if not ignored:
            return
        ignore_case = self.git("config", "--bool", "core.ignorecase", check=False) == "true"
        if ignore_case:
            ignored = ignored.casefold()
        files = set(ignored.split("\0")) - {""}
        folders = set()
        for path in files:
            while "/" in path:
                path = path.rsplit("/", 1)[0]
                folders.add(path)
        for target in targets:
            names = self._run(["ls-tree", "-rz", "--name-only", target], cwd=self.top).stdout
            if ignore_case:
                names = names.casefold()
            for name in names.split("\0"):
                parent = name
                while parent and parent not in files:
                    parent = parent.rpartition("/")[0]
                if parent or name in folders:
                    raise RewindError("Move the ignored file blocking %r before continuing." % name)

    def preflight(self, expected, *targets):
        self.verify_position(expected)
        self.check_ignored(*targets)
        staged = self._run(["diff", "--cached", "--no-renames", "--name-only", "-z"],
                           cwd=self.top).stdout
        if staged:
            ignored = self._run(["ls-files", "--cached", "--ignored", "--exclude-standard", "-z"],
                                cwd=self.top).stdout
            if (set(staged.split("\0")) & set(ignored.split("\0"))) - {""}:
                raise RewindError("Staged paths match ignore rules. Commit or stash them first.")
            edited = self._run(["diff", "--no-renames", "--name-only", "-z"],
                               cwd=self.top).stdout
            if (set(staged.split("\0")) & set(edited.split("\0"))) - {""}:
                raise RewindError("A file has separate staged and working versions. "
                                  "Commit or stash the staged version first.")

    def is_dirty(self):
        return bool(self.git("status", "--porcelain"))

    def short(self, sha):
        return sha[:7]

    # ---------- timeline ----------
    def timeline(self, limit=20):
        """Entries newest-first. Each entry's sha is the state AFTER that action."""
        branch = self.branch()
        ref = "refs/heads/" + branch if branch else "HEAD"
        res = self._run(["reflog", "show", "-n%d" % limit,
                         "--format=%H%x1f%gs%x1f%ct", ref], check=False)
        entries = []
        for line in res.stdout.splitlines():
            parts = line.split("\x1f")
            if len(parts) == 3:
                entries.append({"sha": parts[0], "raw": parts[1],
                                "text": describe(parts[1]), "time": int(parts[2])})
        return entries

    # ---------- restore points ----------
    def snapshot(self, reason="manual"):
        """Save HEAD + the whole working tree (incl. untracked files) under
        refs/rewind/. Does not touch the user's branch, index or files."""
        branch, head = self.position()
        reason = " ".join(reason.splitlines()).replace("\x1f", " ")
        # A terminal guard and several desktop windows can snapshot concurrently.
        with tempfile.TemporaryDirectory(prefix="rewind-") as temp:
            env = {"GIT_INDEX_FILE": os.path.join(temp, "index")}
            if head:
                self._run(["read-tree", head], env=env, cwd=self.top)
            self._run(["add", "-A"], env=env, cwd=self.top)
            tree = self._run(["write-tree"], env=env, cwd=self.top).stdout.strip()
        msg = "git-rewind restore point\n\nbranch: %s\nhead: %s\nreason: %s\n" % (
            branch or "(detached)", head or "none", reason)
        args = ["commit-tree", tree, "-m", msg]
        if head:
            args += ["-p", head]
        env = {"GIT_AUTHOR_NAME": "git-rewind", "GIT_AUTHOR_EMAIL": "rewind@localhost",
               "GIT_COMMITTER_NAME": "git-rewind", "GIT_COMMITTER_EMAIL": "rewind@localhost"}
        commit = self._run(args, env=env).stdout.strip()
        if self.position() != (branch, head):
            raise RewindError("Branch changed while capturing files. Try again.")
        name = SNAPSHOT_NS + str(time.time_ns())
        self.git("update-ref", name, commit, "")
        self.prune(MAX_POINTS)
        return name

    def points(self):
        """Restore points, newest first."""
        res = self._run(["for-each-ref", "--sort=-refname",
                         "--format=%(refname)%1f%(objectname)%1f%(committerdate:unix)%1f%(contents)%1e",
                         SNAPSHOT_NS])
        out = []
        for rec in res.stdout.split("\x1e"):
            rec = rec.strip("\n")
            if not rec:
                continue
            parts = rec.split("\x1f")
            if len(parts) < 4:
                continue
            meta = {}
            for key, value in re.findall(r"^(branch|head|reason): (.*)$", parts[3], re.M):
                meta.setdefault(key, value)
            out.append({"ref": parts[0], "snap": parts[1], "time": int(parts[2]),
                        "branch": meta.get("branch", "?"), "head": meta.get("head", "none"),
                        "reason": meta.get("reason", "")})
        return out

    def restore_point(self, point, expected=None):
        """Put branch + working tree back exactly as saved in `point`."""
        if self.operation_in_progress():
            raise RewindError("Finish or abort %s first." % self.operation_in_progress())
        expected = expected or self.position()
        cur = expected[0] or "(detached)"
        if point["branch"] != cur:
            raise RewindError("That restore point was made on '%s' but you are on '%s'. "
                              "Run: git switch %s" % (point["branch"], cur, point["branch"]))
        if not any(p == point for p in self.points()):
            raise RewindError("The restore point changed. Review the list again.")
        # The snapshot parent is authoritative, even with a malformed message.
        parents = self.git("rev-list", "--parents", "-1", point["snap"]).split()[1:]
        if parents != ([] if point["head"] == "none" else [point["head"]]):
            raise RewindError("The saved branch position does not match this snapshot.")
        if point["head"] == "none" and expected[1]:
            raise RewindError("This point predates the first commit. Recover individual files instead.")
        self.preflight(expected, *parents, point["snap"])
        self.snapshot("before restoring a restore point")
        self.verify_position(expected)
        if point["head"] != "none":
            self.git("reset", "--hard", point["head"], env=REWIND_ENV)
        # Git handles deleted paths, spaces, non-ASCII names and empty snapshots.
        # Avoid parsing quoted diff output or removing paths by hand.
        if point["head"] == "none" or not self.ok("diff", "--quiet", point["head"], point["snap"], "--"):
            self._run(["restore", "--source=" + point["snap"], "--staged", "--worktree", "--", "."],
                      cwd=self.top)
        self._run(["reset", "-q"], cwd=self.top)

    # ---------- analysis ----------
    def commits_between(self, a, b):
        """Commits reachable from b but not from a, newest first, as (sha, subject)."""
        out = self.git("log", "--format=%h%x1f%s", "%s..%s" % (a, b))
        return [tuple(l.split("\x1f", 1)) for l in out.splitlines() if l]

    def pushed(self, sha):
        """Names of remote branches that already contain `sha`."""
        out = self._run(["branch", "-r", "--contains", sha], check=False).stdout
        return [l.strip() for l in out.splitlines() if l.strip() and "->" not in l]

    def lost_commits(self, limit=300):
        """Commits seen in the reflog that no branch, tag or remote can reach."""
        res = self._run(["reflog", "show", "--all", "-n%d" % limit,
                         "--format=%H%x1f%gs%x1f%ct"], check=False)
        seen, lost = set(), []
        for line in res.stdout.splitlines():
            parts = line.split("\x1f")
            if len(parts) != 3 or parts[0] in seen:
                continue
            seen.add(parts[0])
            sha = parts[0]
            held = self._run(["for-each-ref", "--contains", sha, "refs/heads",
                              "refs/remotes", "refs/tags"], check=False).stdout.strip()
            if not held:
                subject = self.git("log", "-1", "--format=%s", sha)
                lost.append({"sha": sha, "subject": subject, "time": int(parts[2]),
                             "kind": "commit"})
        return lost

    def undo_to(self, reason, target, hard=False, expected=None):
        """Keep the safety point even when Git cannot complete the reset."""
        expected = expected or self.position()
        self.preflight(expected, target)
        self.snapshot("before undoing: " + reason)
        self.verify_position(expected)
        try:
            self.git("reset", "--hard" if hard else "--keep", target, env=REWIND_ENV)
        except RewindError as err:
            raise RewindError("%s\nReset failed. Your checkpoint is retained. "
                              "Review git status and git rewind points." % err)

    def prune(self, keep=20):
        """Delete only unchanged refs and report the number actually removed."""
        if keep < 0:
            raise RewindError("The number of points to keep cannot be negative.")
        removed = 0
        for point in self.points()[keep:]:
            if self.ok("update-ref", "-d", point["ref"], point["snap"]):
                removed += 1
        return removed

    def dangling_commits(self, limit=60):
        """Deep scan with `git fsck`: finds dropped stashes and long-orphaned commits."""
        res = self._run(["fsck", "--no-reflogs", "--no-progress"], check=False)
        shas = [l.split()[-1] for l in res.stdout.splitlines() if l.startswith("dangling commit")]
        found = []
        for sha in shas[:limit]:
            info = self._run(["log", "-1", "--format=%ct%x1f%P%x1f%s", sha], check=False).stdout.strip()
            parts = info.split("\x1f")
            if len(parts) != 3:
                continue
            ts, parents, subject = parts
            if subject.startswith(("index on ", "untracked files on ")):
                continue  # internal helper commits that belong to a stash
            is_stash = len(parents.split()) == 2 and re.match(r"^(WIP on|On) [^:]+: ", subject)
            found.append({"sha": sha, "subject": subject, "time": int(ts or 0),
                          "kind": "stash" if is_stash else "commit"})
        return sorted(found, key=lambda x: -x["time"])


# ---------- plain-English descriptions ----------
_RULES = [
    (r"^commit \(initial\): (.*)", lambda m: 'You made the first commit: "%s"' % m.group(1)),
    (r"^commit \(amend\): (.*)", lambda m: 'You amended the last commit: "%s"' % m.group(1)),
    (r"^commit \(merge\): (.*)", lambda m: "You completed a merge: %s" % m.group(1)),
    (r"^commit: (.*)", lambda m: 'You committed: "%s"' % m.group(1)),
    (r"^merge (\S+)", lambda m: "You merged '%s' into this branch" % m.group(1)),
    (r"^pull.*", lambda m: "You pulled changes from the remote"),
    (r"^rewind: .*", lambda m: "git-rewind restored an earlier state"),
    (r"^reset: moving to (.*)", lambda m: "You reset the branch to %s" % _short(m.group(1))),
    (r"^rebase.*", lambda m: "You rebased this branch"),
    (r"^cherry-pick: (.*)", lambda m: 'You cherry-picked: "%s"' % m.group(1)),
    (r"^revert: (.*)", lambda m: "You reverted: %s" % m.group(1)),
    (r"^checkout: moving from (\S+) to (\S+)",
     lambda m: "You switched from '%s' to '%s'" % (m.group(1), m.group(2))),
    (r"^branch: Created from (.*)", lambda m: "Branch created from %s" % m.group(1)),
    (r"^clone: (.*)", lambda m: "Repository cloned"),
]


def _short(ref):
    return ref[:7] if re.fullmatch(r"[0-9a-f]{40}", ref) else ref


def describe(raw):
    for pattern, fn in _RULES:
        m = re.match(pattern, raw)
        if m:
            return fn(m)
    return raw


def ago(ts, now=None):
    d = int((now or time.time()) - ts)
    if d < 60:
        return "just now"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if d >= size:
            n = d // size
            return "%d %s%s ago" % (n, unit, "" if n == 1 else "s")
    return "just now"
