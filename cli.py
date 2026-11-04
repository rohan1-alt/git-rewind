"""Command-line interface for git-rewind."""

import argparse
import sys

from . import __version__
from .core import Repo, RewindError, ago

COLOR = sys.stdout.isatty()


def c(text, code):
    return "\033[%sm%s\033[0m" % (code, text) if COLOR else text


def bold(t): return c(t, "1")
def dim(t): return c(t, "90")
def green(t): return c(t, "32")
def yellow(t): return c(t, "33")
def red(t): return c(t, "31")
def cyan(t): return c(t, "36")


def ask(prompt, assume_yes=False):
    if assume_yes:
        return True
    try:
        return input(prompt + " [y/N]: ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


# ---------- commands ----------
def cmd_undo(repo, a):
    busy = repo.operation_in_progress()
    if busy:
        raise RewindError("You are in the middle of %s. Finish it, or abort it "
                          "(for example: git rebase --abort), then try again." % busy)
    entries = repo.timeline(a.limit)
    if len(entries) < 2:
        raise RewindError("There is nothing to undo yet.")

    where = repo.branch()
    if where is None:
        print(yellow("Note: you are on a detached HEAD, so this shows HEAD's history."))
    print(bold("\nWhat happened on '%s' (newest first):\n" % (where or "HEAD")))
    for i, e in enumerate(entries[:-1]):
        tag = dim("   <- latest") if i == 0 else ""
        print("  %s  %s  %s  %s%s" % (cyan(str(i).rjust(2)), green(repo.short(e["sha"])),
                                      e["text"][:60].ljust(60), dim(ago(e["time"])), tag))
    print(dim("\n  Undoing a step also undoes everything after it.\n"))

    if a.last:
        pick = 0
    elif a.pick is not None:
        pick = a.pick
    else:
        try:
            raw = input("Which step do you want to undo? (number, Enter to cancel): ").strip()
        except EOFError:
            raw = ""
        if not raw:
            print("Cancelled. Nothing changed.")
            return 0
        if not raw.isdigit():
            raise RewindError("Please type a number from the list.")
        pick = int(raw)
    if pick < 0 or pick >= len(entries) - 1:
        raise RewindError("Step %d is not in the list." % pick)

    target = entries[pick + 1]["sha"]          # state just before that step
    head = repo.head()
    removed = repo.commits_between(target, head)
    restored = repo.commits_between(head, target)

    print(bold("\nPlan: undo this step -> ") + entries[pick]["text"])
    print("  Branch goes back to %s." % green(repo.short(target)))
    for sha, subj in removed:
        print("  %s %s %s" % (red("-"), sha, subj))
    for sha, subj in restored:
        print("  %s %s %s" % (green("+"), sha, subj))
    stat = repo.git("diff", "--stat", target, head)
    if stat:
        print(dim("\n" + stat))

    if removed:
        remotes = repo.pushed(head)
        if remotes:
            print(yellow("\nWarning: these commits are already on %s. Undoing them here means "
                         "you would need to force-push. If others use this branch, "
                         "consider 'git revert' instead." % ", ".join(remotes[:2])))
    if repo.is_dirty():
        print(dim("\nYou have uncommitted changes. They are saved first and kept in place."))

    if a.dry_run:
        print(bold("\nDry run: nothing was changed."))
        return 0
    if not ask("\nGo ahead?", a.yes):
        print("Cancelled. Nothing changed.")
        return 0

    ref = repo.snapshot("before undoing: " + entries[pick]["text"])
    try:
        repo.git("reset", "--hard" if a.hard else "--keep", target)
    except RewindError as err:
        print(red("\nCould not undo safely: ") + str(err))
        print("Your files were not touched. Re-run with --hard to force it "
              "(your uncommitted work is still saved and can be brought back "
              "with 'git rewind redo').")
        repo.git("update-ref", "-d", ref)
        return 1
    print(green("\nDone.") + " You are back at %s." % repo.short(target))
    print("Changed your mind?  " + bold("git rewind redo"))
    return 0


def cmd_redo(repo, a):
    pts = repo.points()
    if not pts:
        raise RewindError("There is no restore point to go back to yet.")
    p = pts[0]
    print("Latest restore point: %s on '%s' (%s)" % (p["reason"], p["branch"], ago(p["time"])))
    if not ask("Restore it?", a.yes):
        print("Cancelled. Nothing changed.")
        return 0
    repo.restore_point(p)
    print(green("Restored.") + " Branch and files are back as they were.")
    return 0


def cmd_points(repo, a):
    pts = repo.points()
    if not pts:
        print("No restore points yet. They are created automatically before every undo.")
        return 0
    print(bold("\nRestore points (newest first):\n"))
    for i, p in enumerate(pts, 1):
        print("  %s  %s  %s  %s" % (cyan(str(i).rjust(2)), p["branch"].ljust(14),
                                   p["reason"][:50].ljust(50), dim(ago(p["time"]))))
    print(dim("\n  Restore one with: git rewind restore <number>\n"))
    return 0


def cmd_restore(repo, a):
    pts = repo.points()
    if a.number < 1 or a.number > len(pts):
        raise RewindError("No restore point number %d. See: git rewind points" % a.number)
    if not ask("Restore point %d?" % a.number, a.yes):
        print("Cancelled. Nothing changed.")
        return 0
    repo.restore_point(pts[a.number - 1])
    print(green("Restored."))
    return 0


def cmd_snapshot(repo, a):
    repo.snapshot(a.message or "manual snapshot")
    print(green("Saved.") + " Your branch and files are stored as a restore point.")
    print("See it with: git rewind points")
    return 0


def cmd_lost(repo, a):
    lost = repo.lost_commits()
    if not lost:
        print(green("Nothing lost.") + " Every commit in your recent history is on a branch or tag.")
        return 0
    print(bold("\nCommits no branch can reach (deleted branches, dropped commits):\n"))
    for i, l in enumerate(lost):
        print("  %s  %s  %s  %s" % (cyan(str(i).rjust(2)), green(repo.short(l["sha"])),
                                  l["subject"][:55].ljust(55), dim(ago(l["time"]))))
    if a.list_only:
        return 0
    try:
        raw = input("\nNumber to rescue as a new branch (Enter to cancel): ").strip()
    except EOFError:
        raw = ""
    if not raw.isdigit() or int(raw) >= len(lost):
        print("Cancelled. Nothing changed.")
        return 0
    sha = lost[int(raw)]["sha"]
    name = "rescued-" + repo.short(sha)
    repo.git("branch", name, sha)
    print(green("Rescued!") + " Look at it with: git switch " + name)
    return 0


# ---------- entry point ----------
def build_parser():
    p = argparse.ArgumentParser(
        prog="git rewind",
        description="Undo almost anything in Git, without ever losing work. "
                    "Run with no command to undo a recent step.")
    p.add_argument("--version", action="version", version="git-rewind " + __version__)
    p.add_argument("-C", dest="path", default=".", help="run in this directory")
    p.add_argument("-n", "--limit", type=int, default=15, help="steps to show (default 15)")
    p.add_argument("--last", action="store_true", help="undo the latest step right away")
    p.add_argument("--pick", type=int, help="undo step number N (for scripts)")
    p.add_argument("--dry-run", action="store_true", help="show the plan, change nothing")
    p.add_argument("--hard", action="store_true",
                   help="also overwrite uncommitted changes that conflict (they stay saved)")
    p.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-y", "--yes", action="store_true", default=argparse.SUPPRESS,
                        help="do not ask for confirmation")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("redo", parents=[common],
                   help="undo the undo (bring back the latest restore point)")
    sub.add_parser("points", help="list restore points")
    r = sub.add_parser("restore", parents=[common], help="restore a numbered restore point")
    r.add_argument("number", type=int)
    s = sub.add_parser("snapshot", help="save a restore point right now")
    s.add_argument("-m", "--message")
    l = sub.add_parser("lost", help="find and rescue lost commits and deleted branches")
    l.add_argument("--list", dest="list_only", action="store_true")
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    handlers = {None: cmd_undo, "redo": cmd_redo, "points": cmd_points,
                "restore": cmd_restore, "snapshot": cmd_snapshot, "lost": cmd_lost}
    try:
        repo = Repo(a.path)
        return handlers[a.cmd](repo, a)
    except RewindError as err:
        print(red("Error: ") + str(err), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled. Nothing changed.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
