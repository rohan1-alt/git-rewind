<div align="center">


# git rewind

**Explore project history, recover code and preview risky Git operations.**

[![Tests on main](https://github.com/rohan1-alt/git-rewind/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/rohan1-alt/git-rewind/actions/workflows/tests.yml?query=branch%3Amain)
[![Requires Python 3.8 or newer](https://img.shields.io/badge/python-3.8%2B-cba6f7.svg)](pyproject.toml)
[![MIT license](https://img.shields.io/badge/license-MIT-a6e3a1.svg)](LICENSE)
[![Contributions welcome](https://img.shields.io/badge/contributions-welcome-89dceb.svg)](CONTRIBUTING.md)

<img src="assets/demo.svg" alt="git rewind demo: pick a step with the arrow keys, undo it, then redo it" width="760">

</div>

Git's reflog records where your branch has been. `git rewind` turns those entries into a timeline
so you can pick a step, preview the commits affected, and undo it.

## Install

With Git, Python 3.8+, and pipx installed, run the following commands.

```sh
pipx install git+https://github.com/rohan1-alt/git-rewind.git
git rewind --version
```

If you use a Python virtual environment, you can install with
`python -m pip install git+https://github.com/rohan1-alt/git-rewind.git`.

## Recovery dashboard

Run `git rewind ui` inside a trusted project and choose **Tools**. The same menu is in
`git rewind widget`. Everything below runs locally. The VS Code extension can open the
widget when this CLI is installed. The standalone extension does not embed the dashboard.

| Tool | What to try |
|---|---|
| Time Machine | Pick a file, then drag the tape slider. Browse every committed tree reachable from HEAD, including unchanged files. The selected path follows you until it disappears or is renamed. |
| Selective recovery | In Time Machine, Lost code or the graph, select lines or a function and click **Save selection**. **Save file** exports the full text. Both download a separate .recovered.txt file. |
| Branch graph | Pick a commit on the local or remote lanes to see its parents' history, story and tree. The graph shows up to 100 commits, including tags. |
| Commit story | Read a factual summary based on the author and paths added, edited or deleted. Merges compare against their first parent. |
| Panic button | Inspect ongoing operations, unmerged paths, recent resets, detached HEAD, edits and available checkpoints before acting. |
| Conflicts | Expand an unmerged file to compare both index stages and their common base. Review the suggestion, edit the working file yourself, test it, then stage it. During rebase the sides have special meanings. |
| Lost code | Search for literal text in recent history, deleted versions, stashes, snapshots and reflog-only commits. Deep search also scans unreachable objects, including dropped stashes. |
| Repository health | Check branch tips older than 90 days, committed files of at least 5 MiB and potentially sensitive filenames. This is a filename heuristic. Review every finding manually. |
| Projects | Monitor the branch, latest commit, edits, operations and snapshot count of every folder registered for this session. Select a project to open it. |
| Simulate & Airbag | Preview a supported Git operation without running it. Use the terminal guard to save a restore point before executing. |

File recovery supports UTF-8 text up to 2 MiB. A selected snippet uses editor line endings.
Lost code searches up to 30 current stashes, 100 snapshots, 100 reflog-only commits,
100 deletions and 100 recent commits. Deep mode adds up to 200 unreachable commits.
Results stop at 80 distinct file versions. Git's garbage collection can remove unreachable
objects. Files Git never recorded cannot be searched. Scans on large repositories can take time.

### Multiple projects

```sh
git rewind -C /path/to/one ui --repo /path/to/two --repo /path/to/three
```

The dashboard refreshes **Projects** every 15 seconds. It only reads folders you register.
Keep the tokenized URL private. Use trusted local repositories, as Git configuration,
filters and hooks can execute programs.

### Command simulator and Airbag

```sh
git rewind simulate reset --hard HEAD~1
git rewind simulate clean -fd
git rewind guard switch feature
```

The first two commands only produce a preview. The last command asks for confirmation,
saves a snapshot and then switches to an existing branch named feature. Review your
current branch and destination before confirming. Use `git rewind points` to locate
the checkpoint and return to its original branch before restoring it.

| Supported syntax after simulate or guard | Preview |
|---|---|
| `reset [--mixed / --hard / --soft] REF` | Commits leaving the branch and changes to staging, tracked files or history, according to mode |
| `clean -fd` | Git's dry run from the repository root |
| `switch LOCAL_BRANCH` | Committed differences between the branches |
| `merge REF` | Predicted merge tree and conflicts when supported by Git, otherwise branch differences |
| `rebase REF` | Candidate commits to replay |
| `cherry-pick REF` | File statistics from the selected commit |

Use a single revision such as HEAD~1, a branch or a commit ID. The simulator accepts
these forms only. Local edits, ignored files, hooks, configuration and conflict resolution
can affect actual results. The web interface has no command execution endpoint.

**Only commands run through git rewind guard get Airbag protection.** Ordinary git calls
and other applications bypass it. Guard refuses staged changes, detached HEAD and interrupted
operations. Commit or stash staged work first. It stops on backup failure and keeps the
checkpoint even when the Git operation fails. The newest 100 restore points are retained.
Save open editor buffers separately. Ignored files, empty folders and files inside submodules
are outside snapshots. A snapshot is local to the repository and cannot replace external backups.

### Optional desktop tray

From a checkout with Git and Python installed, run once:

```sh
python -m pip install ".[tray]"
```

Launch **git-rewind-tray** from your Python scripts directory. On Windows you can
create a desktop shortcut to **git-rewind-tray.exe**. Pick one or more trusted folders.
Use the tray menu to open the dashboard, open a project widget, save its files from disk,
or quit. The tray process owns the server. Closing a browser window leaves it running.

The optional launcher uses pystray and Pillow. The graphical folder chooser needs Tk.
A desktop with a working notification area and menu support is required. On Linux use an
AppIndicator-compatible desktop. To skip the chooser, run `git rewind tray /path/to/one /path/to/two`.
The CLI and dashboard still use only the standard library.

## Recover a single file in VS Code

The [VS Code extension](vscode/README.md) lets you browse local reflog entries and restore points,
compare two versions in the editor, and open a deleted file as an **unsaved copy**.
History and single-file recovery work with Git alone. The snapshot and widget buttons use the CLI above.

From a source checkout, build and install the local extension with Python and the VS Code CLI.

```sh
cd vscode
python package.py
code --install-extension git-rewind-0.3.0.vsix
```

Select the double-arrow icon in the Activity Bar. Expand a revision and click a filename to see
the diff, or hover and click the copy icon to rescue the older text.

## Keep Git Rewind beside your editor

Run this inside a local repository, or use `git rewind -C /path/to/repo widget`.

```sh
git rewind widget
```

The widget requests a compact app window in Chrome, Chromium or Edge when detected.
Other browsers open a compact page. Use **Pin on top** if your browser offers it.
Keep the original window open while pinned. Close the floating window to return.
For a wider, two-column view use `git rewind ui`.

- Check staged, edited and new files. The visible window refreshes every 15 seconds.
- Choose **+ Snapshot** before an experiment. Name it so you can find it later.
- Pick a **Timeline** action to preview moving back to just before it. Use ↑ and ↓ to explore.
  Check the destination hash, outgoing and returning commits, and file summary before confirming.
- To redo, open **Restore points** and select the automatic point saved before the rewind.
  This list only shows points for the current branch.

Drag the orange slider to browse older entries on the left and newer ones on the right.
The counter reads from newest (01). Selection only updates the preview.

Both windows require a branch with a commit. You can snapshot local edits, but must commit
or stash them before rewinding or restoring. Snapshots omit ignored files and separate staged
versions. The terminal commands remain available for more advanced recovery.

The server listens on loopback. Keep its private URL to yourself. Use `--no-open` to print
the address without launching a browser. Stop the server with Ctrl+C in the terminal.

## No terminal? Use the browser extension

The `extension/` folder is a pop-up for Edge and Chrome that works on **GitHub itself**: open any of your
repos, click the git rewind icon, pick a commit, press **Rewind**. A backup branch is always created first,
and **Undo last rewind** puts it back.

1. Open `edge://extensions` (or `chrome://extensions`), turn on **Developer mode**, click **Load unpacked**, choose the `extension` folder.
2. Click the icon on a repo page and follow the one-time token setup (a fine-grained token with *Contents: Read and write*).

It moves the branch on GitHub (not the folder on your computer), so run `git pull` afterwards. Branch protection rules may block it, which is a good thing.

## Use (terminal)

```
git rewind
```

Use the arrow keys to pick a step, press Enter, confirm. That's it. Changed your mind? `git rewind redo`.

| Command | What it does |
|---|---|
| `git rewind` | Pick a recent step (arrow keys, live preview) and undo it |
| `git rewind --last` | Undo the latest step right away |
| `git rewind --dry-run` | Show exactly what would happen, change nothing |
| `git rewind redo` | Undo the undo |
| `git rewind snapshot -m "before experiment"` | Save a restore point of your branch and files now |
| `git rewind points` / `show N` / `restore N` | List, inspect and restore restore points |
| `git rewind lost` | Rescue deleted branches and dropped commits |
| `git rewind lost --deep` | Deeper scan: finds **dropped stashes** too |
| `git rewind prune --keep 20` | Clean up old restore points (also automatic) |

Handy flags: `-y` skip confirmation, `-n 30` more history, `--pick N` for scripts, `--hard` to overwrite conflicting edits (check the restore-point limits below first).

## What makes it different

- **Automatic restore points.** Before each undo, it records the branch position and working-tree files, including untracked files that Git would ordinarily add.
- **Redo.** Return to the latest restore point for your current branch with `git rewind redo`.
- **Plain English.** "You merged 'feature' into this branch", not `HEAD@{3}: merge feature: Merge made by the 'ort' strategy`.
- **Looks before it leaps.** Live preview, `--dry-run`, a warning if a local remote-tracking branch contains your current tip, and it refuses to run in the middle of a rebase or merge.
- **Finds what Git "lost".** Deleted branches, dropped commits, dropped stashes.
- **Standard-library Python.** Git is the only external program the CLI needs. CI is configured for Linux, macOS and Windows.

## How it keeps your work safe

Restore points live under `refs/rewind/` in your repository. Creating one doesn't touch your branch,
your staging area or your files. The default undo uses Git's keep mode. A failed reset retains its
checkpoint. Review `git status` and `git rewind points` before retrying.
The newest 100 restore points are kept across branches.

Hard reset can replace tracked edits. Git Rewind checks for ignored paths blocking the
destination and stops if a file has both staged and unstaged edits. Save independent
copies of important untracked and ignored files. Avoid editing the repository in
another process during recovery. A preview and the subsequent Git command are separate steps.

## FAQ

**`git rewind` says "not a git command" on Windows.**
Python's scripts folder isn't on your PATH. Install with the pipx command above, then run `pipx ensurepath`
and open a new terminal. Until then, `python -m git_rewind` always works.

**Can it undo things I already pushed?**
It can move your local branch back. Check which commits your teammates already have before changing shared history. On a shared branch, `git revert` records a new commit that reverses the change.

**Can it recover something from months ago?**
Recovery depends on which reflog entries and objects Git still retains. Reflog expiration and garbage collection can remove the history that `lost` searches.

**Does it remember what was staged vs. unstaged?**
Restore points record the working-tree version of a file. If you stage one version and then edit it again, the separately staged contents are absent from the restore point. Commit or stash that version before using `--hard`. Ignored, untracked files are also outside the snapshot.

## Develop

```
pip install -e .
python -m unittest discover -s tests -v
node --test tests/studio.test.js vscode/test.js
```

For setup instructions, bug reports, and pull requests, see the [contribution guide](CONTRIBUTING.md).

## License

MIT, by Rohan Anand.
