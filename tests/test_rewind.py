import os
import subprocess
import tempfile
import unittest
from unittest import mock

from git_rewind import cli
from git_rewind.cli import main
from git_rewind.core import Repo, describe


def sh(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


def write(cwd, name, text):
    with open(os.path.join(cwd, name), "w") as f:
        f.write(text)


def read(cwd, name):
    with open(os.path.join(cwd, name)) as f:
        return f.read()


class RewindTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        sh(self.d, "init", "-q", "-b", "main")
        sh(self.d, "config", "user.email", "t@t.t")
        sh(self.d, "config", "user.name", "T")
        for n in ("one", "two", "three"):
            write(self.d, "f.txt", n)
            sh(self.d, "add", "-A")
            sh(self.d, "commit", "-qm", n)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return main(["-C", self.d] + list(args))

    def test_describe_is_plain_english(self):
        self.assertEqual(describe("commit: fix bug"), 'You committed: "fix bug"')
        self.assertIn("switched", describe("checkout: moving from a to b"))
        self.assertIn("rebased", describe("rebase (finish): returning to refs/heads/x"))

    def test_own_moves_are_labelled_and_hashes_are_short(self):
        self.run_cli("--last", "-y")
        texts = [e["text"] for e in Repo(self.d).timeline()]
        self.assertEqual(texts[0], "git-rewind restored an earlier state")
        sha = "a" * 40
        self.assertEqual(describe("reset: moving to " + sha), "You reset the branch to aaaaaaa")

    def test_undo_last_commit_and_redo(self):
        self.assertEqual(self.run_cli("--last", "-y"), 0)
        self.assertEqual(sh(self.d, "log", "--format=%s").splitlines(), ["two", "one"])
        self.assertEqual(self.run_cli("redo", "-y"), 0)
        self.assertEqual(sh(self.d, "log", "--format=%s").splitlines(), ["three", "two", "one"])

    def test_uncommitted_and_untracked_work_survives_undo_and_redo(self):
        write(self.d, "new.txt", "brand new")      # untracked
        write(self.d, "g.txt", "x")
        sh(self.d, "add", "g.txt")                 # staged
        self.assertEqual(self.run_cli("--last", "-y", "--hard"), 0)
        self.assertEqual(self.run_cli("redo", "-y"), 0)
        self.assertEqual(read(self.d, "new.txt"), "brand new")
        self.assertEqual(read(self.d, "g.txt"), "x")
        self.assertEqual(read(self.d, "f.txt"), "three")

    def test_conflicting_local_changes_are_refused_not_lost(self):
        write(self.d, "f.txt", "my precious edit")
        code = self.run_cli("--last", "-y")
        self.assertEqual(code, 1)
        self.assertEqual(read(self.d, "f.txt"), "my precious edit")
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "three")

    def test_dry_run_changes_nothing(self):
        before = sh(self.d, "rev-parse", "HEAD")
        self.assertEqual(self.run_cli("--last", "--dry-run"), 0)
        self.assertEqual(sh(self.d, "rev-parse", "HEAD"), before)
        self.assertEqual(Repo(self.d).points(), [])

    def test_refuses_during_merge_conflict(self):
        sh(self.d, "switch", "-qc", "side", "HEAD~1")
        write(self.d, "f.txt", "side")
        sh(self.d, "commit", "-qam", "side")
        sh(self.d, "switch", "-q", "main")
        subprocess.run(["git", "merge", "side"], cwd=self.d, capture_output=True)
        self.assertIsNotNone(Repo(self.d).operation_in_progress())
        self.assertEqual(self.run_cli("--last", "-y"), 1)

    def test_undo_a_reset_hard(self):
        sh(self.d, "reset", "-q", "--hard", "HEAD~2")
        self.assertEqual(self.run_cli("--last", "-y"), 0)
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "three")

    def test_undo_a_rebase(self):
        sh(self.d, "switch", "-qc", "feat", "HEAD~1")
        write(self.d, "h.txt", "h")
        sh(self.d, "add", "-A")
        sh(self.d, "commit", "-qm", "feat work")
        before = sh(self.d, "rev-parse", "HEAD")
        sh(self.d, "rebase", "-q", "main")
        self.assertNotEqual(sh(self.d, "rev-parse", "HEAD"), before)
        self.assertEqual(self.run_cli("--last", "-y"), 0)
        self.assertEqual(sh(self.d, "rev-parse", "HEAD"), before)

    def test_lost_branch_can_be_rescued(self):
        sh(self.d, "switch", "-qc", "temp")
        write(self.d, "t.txt", "t")
        sh(self.d, "add", "-A")
        sh(self.d, "commit", "-qm", "precious work")
        sh(self.d, "switch", "-q", "main")
        sh(self.d, "branch", "-D", "temp")
        lost = Repo(self.d).lost_commits()
        self.assertEqual([l["subject"] for l in lost], ["precious work"])

    def test_snapshot_command_and_points(self):
        write(self.d, "wip.txt", "wip")
        self.assertEqual(self.run_cli("snapshot", "-m", "before experiment"), 0)
        pts = Repo(self.d).points()
        self.assertEqual(len(pts), 1)
        self.assertEqual(pts[0]["reason"], "before experiment")
        os.remove(os.path.join(self.d, "wip.txt"))
        self.assertEqual(self.run_cli("restore", "1", "-y"), 0)
        self.assertEqual(read(self.d, "wip.txt"), "wip")

    def test_snapshot_does_not_disturb_branch_or_index(self):
        write(self.d, "g.txt", "x")
        sh(self.d, "add", "g.txt")
        head = sh(self.d, "rev-parse", "HEAD")
        self.run_cli("snapshot")
        self.assertEqual(sh(self.d, "rev-parse", "HEAD"), head)
        self.assertEqual(sh(self.d, "status", "--porcelain"), "A  g.txt")

    def test_interactive_picker_is_wired_into_undo(self):
        with mock.patch.object(cli, "can_interact", return_value=True), \
             mock.patch.object(cli, "pick", return_value=0):
            self.assertEqual(self.run_cli("-y"), 0)
        self.assertEqual(sh(self.d, "log", "-1", "--format=%s"), "two")

    def test_quitting_the_picker_changes_nothing(self):
        before = sh(self.d, "rev-parse", "HEAD")
        with mock.patch.object(cli, "can_interact", return_value=True), \
             mock.patch.object(cli, "pick", return_value=None):
            self.assertEqual(self.run_cli("-y"), 0)
        self.assertEqual(sh(self.d, "rev-parse", "HEAD"), before)

    def test_prune_keeps_only_the_newest(self):
        for i in range(5):
            self.run_cli("snapshot", "-m", "s%d" % i)
        self.assertEqual(self.run_cli("prune", "--keep", "2"), 0)
        pts = Repo(self.d).points()
        self.assertEqual([p["reason"] for p in pts], ["s4", "s3"])

    def test_deep_scan_finds_a_dropped_stash(self):
        write(self.d, "f.txt", "half-finished work")
        sh(self.d, "stash")
        sh(self.d, "stash", "drop")
        found = Repo(self.d).dangling_commits()
        stashes = [f for f in found if f["kind"] == "stash"]
        self.assertEqual(len(stashes), 1)
        self.assertTrue(stashes[0]["subject"].startswith("WIP on main"))

    def test_show_a_restore_point(self):
        write(self.d, "wip.txt", "wip")
        self.run_cli("snapshot", "-m", "demo")
        self.assertEqual(self.run_cli("show", "1"), 0)
        self.assertEqual(self.run_cli("show", "9"), 1)

    def test_not_a_repo(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(main(["-C", empty, "--last"]), 1)


if __name__ == "__main__":
    unittest.main()
