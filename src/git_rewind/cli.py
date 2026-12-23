"""Command-line interface for git-rewind."""

import argparse
import sys

from . import __version__
from . import ui
from .core import REWIND_ENV, Repo, RewindError, ago
from .ui import S, bold, can_interact, clip, cyan, dim, green, magenta, pick, red, yellow


def ask(prompt, assume_yes=False):
    if assume_yes:
        return True
    try:
        return input(prompt + " [y/N]: ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def header(where):
    print("\n  %s%s" % (magenta(bold("git rewind")), dim("  %s  %s" % (S["mid"], where))))


# ---------- interactive picker pieces ----------
def make_row(steps):
    def row(i, selected, width):
        when = ago(steps[i]["time"])
        room = max(12, width - 8 - len(when))
        text = clip(steps[i]["text"], room).ljust(room)
        if selected:
            return "  %s %s %s  %s" % (cyan(S["pointer"]), cyan(S["dot"]), bold(text), dim(when))
        return "    %s %s  %s" % (dim(S["dot"]), text, dim(when))
    return row


def make_preview(repo, entries, head):
    cache, pushed = {}, []

    def preview(i, width):
        if i not in cache:
            target = entries[i + 1]["sha"]
            cache[i] = (repo.commits_between(target, head),
                        repo.commits_between(head, target),
                        repo.git("diff", "--shortstat", target, head, check=False))
        removed, restored, stat = cache[i]
        bar = "  " + dim(S["bar"]) + " "
        room = width - 14
        out = [bar + bold("Undoing this step will:")]
        if not removed and not restored:
            out.append(bar + dim("only move the branch pointer (no commits change)"))
        for sha, subj in removed[:4]:
            out.append(bar + red(S["minus"]) + " " + sha + " " + clip(subj, room))
        if len(removed) > 4:
            out.append(bar + dim("  ...and %d more" % (len(removed) - 4)))
        for sha, subj in restored[:2]:
            out.append(bar + green(S["plus"]) + " " + sha + " " + clip(subj, room))
        if stat:
            out.append(bar + dim(clip(stat.strip(), room + 6)))
        if removed:
            if not pushed:
                pushed.append(repo.pushed(head))
            if pushed[0]:
                out.append(bar + yellow(S["warn"] + " already pushed to " + clip(pushed[0][0], 30)))
        return out
    return preview


def show_plan(repo, entry, target, head, a):
    removed = repo.commits_between(target, head)
    restored = repo.commits_between(head, target)
    print("\n  %s  undo this step: %s" % (bold("Plan"), entry["text"]))
    print("  " + dim(S["rule"] * 40))
    print("  Branch goes back to %s" % green(repo.short(target)))
    for sha, subj in removed:
        print("    %s %s %s" % (red(S["minus"]), sha, subj))
    for sha, subj in restored:
        print("    %s %s %s" % (green(S["plus"]), sha, subj))
    stat = repo.git("diff", "--stat", target, head)
    if stat:
        print(dim("\n" + "\n".join("  " + l for l in stat.splitlines())))
    if removed:
        remotes = repo.pushed(head)
        if remotes:
            print(yellow("\n  Warning: these commits are already on %s. Undoing them here means "
                         "you would need to force-push. If others use this branch, "
                         "consider 'git revert' instead." % ", ".join(remotes[:2])))
    if repo.is_dirty():
        print(dim("\n  You have uncommitted changes. They are saved first and kept in place."))


# ---------- commands ----------
def cmd_undo(repo, a):
    busy = repo.operation_in_progress()
    if busy:
        raise RewindError("You are in the middle of %s. Finish it, or abort it "
                          "(for example: git rebase --abort or git merge --abort), then try again." % busy)
    entries = repo.timeline(a.limit)
    if len(entries) < 2:
        raise RewindError("There is nothing to undo yet.")
    steps = entries[:-1]
    head = repo.head()
    where = repo.branch()
    if where is None:
        print(yellow("Note: you are on a detached HEAD, so this shows HEAD's history."))

    if a.last:
        chosen = 0
    elif a.pick is not None:
        chosen = a.pick
    elif can_interact():
        header(where or "detached HEAD")
        print()
        chosen = pick(len(steps), make_row(steps), make_preview(repo, entries, head),
                      dim("  %s choose  %s  enter undo  %s  q quit" % (S["arrows"], S["mid"], S["mid"])))
        if chosen is None:
            print("  Cancelled. Nothing changed.")
            return 0
    else:
        header(where or "detached HEAD")
        print()
        for i, e in enumerate(steps):
            print("  %s  %s  %s  %s" % (cyan(str(i).rjust(2)), green(repo.short(e["sha"])),
                                      clip(e["text"], 60).ljust(60), dim(ago(e["time"]))))
        print(dim("\n  Undoing a step also undoes everything after it.\n"))
        try:
            raw = input("  Which step do you want to undo? (number, Enter to cancel): ").strip()
        except EOFError:
            raw = ""
        if not raw:
            print("  Cancelled. Nothing changed.")
            return 0
        if not raw.isdigit():
            raise RewindError("Please type a number from the list.")
        chosen = int(raw)

    if chosen < 0 or chosen >= len(steps):
        raise RewindError("Step %d is not in the list." % chosen)
    entry = steps[chosen]
    target = entries[chosen + 1]["sha"]          # the state just before that step

    show_plan(repo, entry, target, head, a)
    if a.dry_run:
        print(bold("\n  Dry run: nothing was changed."))
        return 0
    if not ask("\n  Go ahead?", a.yes):
        print("  Cancelled. Nothing changed.")
        return 0

    ref = repo.snapshot("before undoing: " + entry["text"])
    try:
        repo.git("reset", "--hard" if a.hard else "--keep", target, env=REWIND_ENV)
    except RewindError as err:
        print(red("\n  Could not undo safely: ") + str(err))
        print("  Your files were not touched. Re-run with --hard to force it "
              "(your uncommitted work is still saved and can be brought back "
              "with 'git rewind redo').")
        repo.git("update-ref", "-d", ref)
        return 1
    print(green("\n  Done.") + " You are back at %s." % repo.short(target))
    print("  Changed your mind?  " + bold("git rewind redo"))
    return 0


def cmd_redo(repo, a):
    pts = repo.points()
    if not pts:
        raise RewindError("There is no restore point to go back to yet.")
    p = pts[0]
    print("  Latest restore point: %s on '%s' (%s)" % (p["reason"], p["branch"], ago(p["time"])))
    if not ask("  Restore it?", a.yes):
        print("  Cancelled. Nothing changed.")
        return 0
    repo.restore_point(p)
    print(green("  Restored.") + " Branch and files are back as they were.")
    return 0


def cmd_points(repo, a):
    pts = repo.points()
    if not pts:
        print("  No restore points yet. They are created automatically before every undo.")
        return 0
    header("restore points")
    print()
    for i, p in enumerate(pts, 1):
        print("  %s  %s  %s  %s" % (cyan(str(i).rjust(2)), p["branch"].ljust(14),
                                   clip(p["reason"], 50).ljust(50), dim(ago(p["time"]))))
    print(dim("\n  See one: git rewind show <number>    Restore one: git rewind restore <number>\n"))
    return 0


def _point(repo, number):
    pts = repo.points()
    if number < 1 or number > len(pts):
        raise RewindError("No restore point number %d. See: git rewind points" % number)
    return pts[number - 1]


def cmd_show(repo, a):
    p = _point(repo, a.number)
    header("restore point %d" % a.number)
    print("\n  %s on '%s', %s" % (p["reason"], p["branch"], ago(p["time"])))
    if p["head"] != "none":
        stat = repo.git("diff", "--stat", p["head"], p["snap"], check=False)
        if stat:
            print(dim("\n  Files saved on top of the commit:\n"))
            print("\n".join("  " + l for l in stat.splitlines()))
        else:
            print(dim("\n  No uncommitted files were saved, only the branch position."))
    print("\n  Restore it with: " + bold("git rewind restore %d" % a.number) + "\n")
    return 0


def cmd_restore(repo, a):
    p = _point(repo, a.number)
    if not ask("  Restore point %d?" % a.number, a.yes):
        print("  Cancelled. Nothing changed.")
        return 0
    repo.restore_point(p)
    print(green("  Restored."))
    return 0


def cmd_snapshot(repo, a):
    repo.snapshot(a.message or "manual snapshot")
    print(green("  Saved.") + " Your branch and files are stored as a restore point.")
    print("  See it with: git rewind points")
    return 0


def cmd_ui(repo, a):
    from .webui import serve
    serve(repo, open_browser=not a.no_open, widget=a.cmd == "widget", projects=a.repo)
    return 0


def cmd_prune(repo, a):
    n = repo.prune(a.keep)
    print(green("  Cleaned up.") + " Removed %d old restore point%s, kept the newest %d."
          % (n, "" if n == 1 else "s", a.keep))
    return 0


def cmd_lost(repo, a):
    lost = repo.lost_commits()
    if a.deep:
        seen = {l["sha"] for l in lost}
        lost += [d for d in repo.dangling_commits() if d["sha"] not in seen]
    if not lost:
        print(green("  Nothing lost.") + " Every commit in your recent history is on a branch or tag."
              + ("" if a.deep else dim("\n  Dropped a stash or look further back? Try: git rewind lost --deep")))
        return 0
    header("lost commits")
    print()
    for i, l in enumerate(lost):
        label = ("stash: " if l["kind"] == "stash" else "") + l["subject"]
        print("  %s  %s  %s  %s" % (cyan(str(i).rjust(2)), green(repo.short(l["sha"])),
                                  clip(label, 55).ljust(55), dim(ago(l["time"]))))
    if a.list_only:
        return 0
    try:
        raw = input("\n  Number to rescue (Enter to cancel): ").strip()
    except EOFError:
        raw = ""
    if not raw.isdigit() or int(raw) >= len(lost):
        print("  Cancelled. Nothing changed.")
        return 0
    item = lost[int(raw)]
    if item["kind"] == "stash":
        print(green("  Found it.") + " Bring the stash back with: "
              + bold("git stash apply " + item["sha"]))
        return 0
    name = "rescued-" + repo.short(item["sha"])
    repo.git("branch", name, item["sha"])
    print(green("  Rescued!") + " Look at it with: " + bold("git switch " + name))
    return 0


# ---------- entry point ----------
def build_parser():
    p = argparse.ArgumentParser(
        prog="git rewind",
        description="Undo almost anything in Git, without ever losing work. "
                    "Run with no command to pick a recent step and undo it.")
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
    sub = p.add_subparsers(dest="cmd", metavar="command")
    sub.add_parser("redo", parents=[common],
                   help="undo the undo (bring back the latest restore point)")
    sub.add_parser("points", help="list restore points")
    sh = sub.add_parser("show", help="see what a restore point contains")
    sh.add_argument("number", type=int)
    r = sub.add_parser("restore", parents=[common], help="restore a numbered restore point")
    r.add_argument("number", type=int)
    s = sub.add_parser("snapshot", help="save a restore point right now")
    s.add_argument("-m", "--message")
    u = sub.add_parser("ui", help="open the clickable window (no commands needed)")
    u.add_argument("--no-open", action="store_true", help="just print the address")
    w = sub.add_parser("widget", help="open a compact desktop window")
    w.add_argument("--no-open", action="store_true", help="just print the address")
    pr = sub.add_parser("prune", help="delete old restore points")
    pr.add_argument("--keep", type=int, default=20, help="how many to keep (default 20)")
    l = sub.add_parser("lost", help="find and rescue lost commits, deleted branches, dropped stashes")
    l.add_argument("--list", dest="list_only", action="store_true")
    l.add_argument("--deep", action="store_true", help="slower, deeper scan (finds dropped stashes)")
    for name in ("simulate", "guard"):
        tool = sub.add_parser(name, parents=[common], help="preview or checkpoint a supported Git command")
        tool.add_argument("words", nargs=argparse.REMAINDER)
    for parser in (u, w):
        parser.add_argument("--repo", action="append", default=[], help="additional trusted project to monitor")
    tray = sub.add_parser("tray", help="open the optional system tray app")
    tray.add_argument("paths", nargs="*", help="trusted projects or omit for folder picker")
    return p


def main(argv=None):
    ui.init()
    a = build_parser().parse_args(argv)
    handlers = {None: cmd_undo, "redo": cmd_redo, "points": cmd_points, "show": cmd_show,
                "restore": cmd_restore, "snapshot": cmd_snapshot, "prune": cmd_prune, "ui": cmd_ui,
                "lost": cmd_lost, "widget": cmd_ui}
    try:
        if a.cmd == "tray":
            from .tray import main as launch
            return launch(a.paths)
        repo = Repo(a.path)
        if a.cmd in ("simulate", "guard"):
            from .guard import command
            return command(repo, a)
        return handlers[a.cmd](repo, a)
    except RewindError as err:
        print(red("Error: ") + str(err), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\n  Cancelled. Nothing changed.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
