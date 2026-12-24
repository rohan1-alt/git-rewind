"""Read-only inspections for Git Rewind's local tools."""
import re
import subprocess
import time
from pathlib import PurePosixPath

from .core import Repo, RewindError, ago
from .guard import simulate


def oid(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value):
        raise RewindError("Select a revision from the timeline.")
    return value


def records(repo, *args):
    return [x for x in repo._run(args, cwd=repo.top).stdout.split("\0") if x]


def inventory(repo, sha):
    for entry in records(repo, "ls-tree", "-rlz", oid(sha)):
        meta, path = entry.split("\t", 1)
        mode, kind, obj, size = meta.split()
        yield dict(path=path, id=obj, size=int(size) if size != "-" else None, kind=kind)


def blob(repo, obj):
    oid(obj)
    if int(repo.git("cat-file", "-s", obj)) > 2 * 1024 * 1024:
        raise RewindError("Preview supports files up to 2 MiB.")
    data = subprocess.run(["git", "cat-file", "blob", obj], cwd=repo.top, capture_output=True)
    if data.returncode or b"\0" in data.stdout:
        raise RewindError("Choose a text file instead of binary data or a submodule.")
    try:
        return data.stdout.decode("utf-8")
    except UnicodeDecodeError:
        raise RewindError("Only UTF-8 files can be previewed.")


def graph(repo):
    if not repo.head():
        return []
    rows = repo.git("log", "--topo-order", "-100", "--branches", "--remotes", "--tags",
                    "HEAD", "--format=%H%x1f%P%x1f%D%x1f%s").splitlines()
    result = []
    for row in rows:
        fields = row.split("\x1f", 3)
        if len(fields) == 4:
            sha, parents, refs, subject = fields
            result.append(dict(sha=sha, parents=parents.split(), refs=refs, subject=subject))
    return result


def story(repo, sha):
    parents = repo.git("rev-list", "--parents", "-1", sha).split()[1:]
    author = repo.git("show", "-s", "--format=%an", sha)
    changes = records(repo, "diff-tree", "--root", "-r", "-z", "--no-renames",
                      "--no-commit-id", "--name-status", *(parents[:1]+[sha]))
    files = list(zip(changes[::2], changes[1::2]))
    parts = []
    for flag, word in (("A", "added"), ("M", "edited"), ("D", "deleted"), ("T", "changed the type of")):
        names = [p for c,p in files if c == flag]
        if names:
            parts.append("%s %d %s (%s%s)" % (word, len(names), "file" if len(names)==1 else "files",
                         ", ".join(names[:3]), "…" if len(names)>3 else ""))
    intro = ("Combined %d lines of history. Compared with the first parent, " % len(parents)
             if len(parents)>1 else "Started the project. " if not parents else "")
    return dict(title=repo.git("show","-s","--format=%s",sha),
                text=intro+author+" "+(", ".join(parts) or "made no file changes")+".",
                files=[{"status":c,"path":p} for c,p in files])


def conflicts(repo):
    paths = {}
    for record in records(repo, "ls-files", "-u", "-z"):
        meta, path = record.split("\t",1)
        mode, sha, stage = meta.split()
        paths.setdefault(path, {})[stage] = sha
    result = []
    for path, stages in paths.items():
        if "2" not in stages or "3" not in stages:
            hint = "One side deleted this file. Decide whether its contents should survive."
        elif "1" not in stages:
            hint = "Both sides added this file. Combine unique sections and remove duplicates."
        else:
            hint = "Compare both versions with the common base. Keep independent changes from each side."
        result.append(dict(path=path, stages=stages, hint=hint))
    return result


def panic(repo):
    busy, branch, head = repo.operation_in_progress(), repo.branch(), repo.head()
    files = conflicts(repo)
    points = [p for p in repo.points() if p["branch"] == branch]
    advice = []
    if files:
        advice.append("Review %d unresolved paths in Conflicts. Edit, test and stage each resolution." % len(files))
    if busy:
        advice.append("Git is in %s. Use git status for the correct continue or abort instructions." % busy)
    if not head:
        advice.append("No commit yet. Save your files and create an initial commit.")
    elif not branch:
        advice.append("Detached HEAD. Create a new branch here before switching away.")
    if repo.is_dirty():
        advice.append("Local changes detected. Save a copy before moving history. Avoid hard reset.")
    events = repo.timeline(3)
    if events and events[0]["raw"].startswith(("reset:", "rebase", "rewind:")):
        advice.append("Recent history move detected. Inspect the previous step in Timeline or search Lost code.")
    if points:
        advice.append("Latest restore point on this branch: %s (%s)." % (points[0]["reason"], ago(points[0]["time"])))
    if not advice:
        advice.append("No obvious interruption. Check the graph for missing commits or search Lost code.")
    return {"advice":advice, "latest":events[0]["text"] if events else "No local history"}


def health(repo):
    stale, large, sensitive = [], [], []
    for line in repo.git("for-each-ref","--format=%(committerdate:unix) %(refname:short)","refs/heads").splitlines():
        ts, name = line.split(" ",1)
        if time.time()-int(ts)>90*86400:
            stale.append(name+" · "+ago(int(ts)))
    head = repo.head()
    files = list(inventory(repo,head)) if head else []
    for f in files:
        if (f["size"] or 0)>=5*1024*1024:
            large.append("%s · %.1f MiB" % (f["path"], f["size"]/1048576))
    paths = {f["path"] for f in files}
    paths.update(records(repo,"ls-files","--cached","--others","--exclude-standard","-z"))
    for path in sorted(paths):
        if re.fullmatch(r"\.env(?:\..*)?|.*\.(?:pem|key|p12|pfx)|id_(?:rsa|ed25519)|credentials(?:\.json)?|\.npmrc",
                        PurePosixPath(path).name, re.I):
            sensitive.append(path)
    return {"Local branch tips over 90 days old":stale, "HEAD files ≥ 5 MiB":large,
            "Potentially sensitive names (review manually)":sensitive}


def search(repo, query, deep):
    if not isinstance(query,str) or not query.strip() or len(query)>150 or any(c in query for c in "\r\n\0"):
        raise RewindError("Enter a single search line, up to 150 characters.")
    sources = {}

    def add(sha,label):
        if sha:
            sources.setdefault(oid(sha),label)

    def stash(sha,label):
        add(sha,label)
        parents = repo.git("rev-list","--parents","-1",sha).split()[1:]
        for p in parents[1:]:
            add(p,label+" · index or new files")

    for sha in repo.git("stash","list","-30","--format=%H").splitlines():
        stash(sha,"Stash")
    if deep:
        data = repo.git("fsck","--no-reflogs","--no-progress","--unreachable",
                        env={"LC_ALL":"C"},check=False)
        for sha in re.findall(r"^unreachable commit ([0-9a-f]+)$",data,re.M)[:200]:
            if repo.git("show","-s","--format=%s",sha).startswith(("On ","WIP on ")):
                stash(sha,"Dropped stash")
            else:
                add(sha,"Unreachable commit")
    for sha in repo.git("rev-list","--reflog","--not","--branches","--tags","--remotes",
                        "-100",check=False).splitlines():
        add(sha,"Reflog only")
    for point in repo.points():
        add(point["snap"],"Snapshot")
    # Older versions contain deleted paths. Include parents even at the history boundary.
    for line in repo.git("log","--branches","--remotes","--tags","--diff-filter=D",
                         "--no-renames","-100","--format=%P").splitlines():
        for parent in line.split():
            add(parent,"Before deletion")
    for sha in repo.git("rev-list","--branches","--remotes","--tags","-100").splitlines():
        add(sha,"History")
    found, seen = [], set()
    keys = list(sources)
    for start in range(0,len(keys),16):
        group=keys[start:start+16]
        out = repo._run(["grep","-I","-i","-l","-z","-F","--no-textconv","-e",query]+group+["--"],
                        cwd=repo.top,check=False)
        if out.returncode not in (0,1):
            raise RewindError(out.stderr.strip() or "Search failed.")
        for hit in out.stdout.split("\0"):
            if not hit:
                continue
            sha,path=hit.split(":",1)
            obj=repo.git("rev-parse","--verify",sha+":"+path)
            if (obj,path) in seen:
                continue
            seen.add((obj,path))
            found.append(dict(id=obj,sha=sha,path=path,source=sources[sha]))
            if len(found)>=80:
                return {"hits":found,"limited":True}
    return {"hits":found,"limited":False}


def dashboard(projects):
    rows=[]
    for i,path in enumerate(projects):
        try:
            project=Repo(path)
            row=dict(path=project.top,branch=project.branch() or "Detached",head=project.head(),
                     dirty=project.is_dirty(),busy=project.operation_in_progress(),points=len(project.points()))
        except (OSError,RewindError):
            row=dict(path=path,error="Unavailable")
        rows.append(dict(row,index=i))
    return {"rows":rows}


def inspect(repo, body, projects):
    action = body.get("tool")
    if action == "projects":
        return dashboard(projects)
    if action == "panic":
        return panic(repo)
    if action == "health":
        return health(repo)
    if action == "history":
        rows = repo.git("log", "--format=%H%x1f%s", "HEAD").splitlines() if repo.head() else []
        return {"commits": [dict(sha=sha, subject=subject) for sha, sep, subject in
                            (line.partition("\x1f") for line in rows) if sep]}
    if action == "graph":
        return {"commits":graph(repo)}
    if action == "story":
        return story(repo,body.get("sha"))
    if action == "conflicts":
        return {"conflicts":conflicts(repo),"rebase":repo.operation_in_progress()=="a rebase"}
    if action == "search":
        return search(repo,body.get("query"),body.get("deep") is True)
    if action == "tree":
        return {"files":list(inventory(repo,body.get("sha")))}
    if action == "blob":
        return {"text":blob(repo,body.get("id"))}
    if action == "simulate" and isinstance(body.get("command"),str):
        return simulate(repo,body["command"].split())
    raise RewindError("Unknown inspection.")
