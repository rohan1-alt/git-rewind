"""Allowlisted command plans. Only the terminal guard can run a plan."""
import os
import re
import tempfile
import subprocess

from .core import RewindError

USAGE = ("Supported commands: reset [--hard|--mixed|--soft] REF, switch BRANCH, "
         "merge REF, rebase REF, cherry-pick REF, clean -fd.")


def parse(words):
    if words[:1] == ["git"]:
        words = words[1:]
    if words == ["clean", "-fd"]:
        return "clean", "-fd", None
    if len(words) == 2 and words[0] in ("reset", "merge", "switch", "rebase", "cherry-pick"):
        op, ref = words
        flag = "--mixed" if op == "reset" else ""
    elif len(words) == 3 and words[0] == "reset" and words[1] in ("--hard", "--soft", "--mixed"):
        op, flag, ref = words
    else:
        raise RewindError(USAGE)
    if len(ref) > 200 or not re.fullmatch(r"[\w@][\w./@~^{}+-]*", ref):
        raise RewindError("Use a single branch, commit ID or revision such as HEAD~1.")
    return op, flag, ref


def simulate(repo, words):
    op, flag, ref = parse(words)
    head = repo.head()
    if not head:
        raise RewindError("Make your first commit before simulating changes.")
    notes = []
    if repo.operation_in_progress() or repo.git("ls-files", "-u"):
        raise RewindError("Resolve the current Git operation or conflicts first.")
    if repo.is_dirty():
        notes.append("Local edits exist. Git may refuse conflicting changes.")
    if op == "clean":
        return {"summary": "Remove non-ignored untracked files and folders under the project root.",
                "files": repo.git("clean", "-nd"), "notes": notes, "args": [op, flag]}
    rev = "refs/heads/" + ref if op == "switch" else ref
    target = repo.git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}")
    args = [op] + ([flag] if flag else []) + [ref if op == "switch" else target]
    diff = ["diff", "--no-ext-diff", "--no-textconv", "--stat", head, target, "--"]
    if op == "reset":
        summary = {"--hard": "Move the branch and replace tracked files and staging. Obstructing untracked files may be removed.",
                   "--mixed": "Move the branch and reset staging. Files on disk stay as they are.",
                   "--soft": "Move the branch only. Files and staging stay as they are."}[flag]
        if flag == "--hard":
            diff = ["diff", "--no-ext-diff", "--no-textconv", "--stat", "-R", target, "--"]
        elif flag == "--mixed":
            diff = ["diff", "--cached", "--no-ext-diff", "--no-textconv", "--stat", "-R", target, "--"]
        else:
            notes.append("File statistics describe the change in branch history only.")
        count = repo.git("rev-list", "--count", target + ".." + head)
        notes.append("Commits leaving this branch: " + count)
        if count != "0" and repo.pushed(head):
            notes.append("HEAD is on a remote branch. Consider reverting shared changes.")
    elif op == "switch":
        summary = "Switch to " + ref + ". Showing committed differences between the two branches."
    elif op == "merge":
        summary = "Integrate the selected history into this branch."
        # Keep merge-tree's generated objects outside the real object database.
        with tempfile.TemporaryDirectory() as tmp:
            objects = os.path.abspath(repo.git_path("objects"))
            env = {"GIT_OBJECT_DIRECTORY": tmp, "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects}
            result = repo._run(["merge-tree", "--write-tree", head, target], check=False, env=env)
            tree = result.stdout.splitlines()[0] if result.stdout else ""
            if result.returncode in (0, 1) and re.fullmatch("[a-f0-9]{40,64}", tree):
                if result.returncode:
                    notes.append("Conflicts predicted. " + result.stdout[len(tree):].strip()[:3000])
                files = repo.git("diff", "--no-ext-diff", "--stat", head, tree, "--", env=env)
                return dict(summary=summary, files=files, args=args, notes=notes, target=target)
            notes.append("Merge calculation unavailable. Showing branch differences only, not the merged result.")
    elif op == "rebase":
        summary = "Replay local commits on the selected base. Commit IDs may change."
        notes.append("Approximation. Showing commits to replay. Git may skip duplicates or stop on conflicts.")
        return dict(summary=summary, files=repo.git("log", "--oneline", target+".."+head),
                    notes=notes, args=args, target=target)
    else:
        summary = "Apply this commit on the current branch."
        notes.append("Showing the original patch statistics. Conflicts are possible.")
        diff = ["show", "--no-ext-diff", "--stat", "--format=%s", target, "--"]
    return dict(summary=summary, files=repo.git(*diff), notes=notes, target=target, args=args)


def guarded(repo, words, confirm):
    """Never proceed on a failed backup, stale HEAD or ambiguous staged changes."""
    head, branch = repo.head(), repo.branch()
    if not branch:
        raise RewindError("Switch to a branch before using Airbag.")
    plan = simulate(repo, words)
    if not confirm(plan):
        return None
    if (head, branch) != (repo.head(), repo.branch()) or repo.operation_in_progress():
        raise RewindError("Branch or operation changed. Review again.")
    if not repo.ok("diff", "--cached", "--quiet", "HEAD", "--"):
        raise RewindError("Commit or stash staged changes first. Airbag saves working files only.")
    if plan["args"][0] == "switch":
        if repo.git("rev-parse", "--verify", "refs/heads/"+plan["args"][1]) != plan["target"]:
            raise RewindError("Destination changed. Review again.")
    if plan["args"][:2] == ["reset", "--hard"] or plan["args"][0] in ("switch", "merge", "rebase", "cherry-pick"):
        repo.check_ignored(plan["target"])
    if simulate(repo, words) != plan:
        raise RewindError("The plan changed during confirmation. Review it again.")
    point = repo.snapshot("Airbag before " + " ".join(words))
    repo.verify_position((branch, head))
    if not repo.ok("diff", "--cached", "--quiet", "HEAD", "--"):
        raise RewindError("Staging changed during backup. Operation cancelled.")
    print("Saved " + point)
    # Let Git own the terminal for editors, progress and conflict hints.
    return subprocess.call(["git"] + plan["args"], cwd=repo.top)


def command(repo, a):
    if parse(a.words)[0] == "clean" and not os.path.samefile(repo.path, repo.top):
        raise RewindError("Run clean from the repository root to confirm its scope.")
    repo.path = repo.top

    def review(plan):
        print("Project: " + repo.top)
        print(plan["summary"])
        for note in plan["notes"]:
            print(note)
        print(plan["files"] or "No file changes listed.")
        if a.cmd == "simulate":
            return False
        print("Snapshots exclude ignored files, submodule contents and unsaved buffers.")
        return a.yes or input("Save a checkpoint and run Git at the project root? [y/N] ").lower() == "y"

    if a.cmd == "simulate":
        review(simulate(repo, a.words))
        return 0
    return guarded(repo, a.words, review) or 0
