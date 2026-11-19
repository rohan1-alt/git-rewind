<div align="center">

# git rewind

**Undo almost anything in Git. Without ever losing your work.**

[![tests](https://github.com/rohan1-alt/git-rewind/actions/workflows/tests.yml/badge.svg)](https://github.com/rohan1-alt/git-rewind/actions/workflows/tests.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-a6e3a1.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.8%2B-cba6f7.svg)
![dependencies](https://img.shields.io/badge/dependencies-none-89dceb.svg)

<img src="assets/demo.svg" alt="git rewind demo: pick a step with the arrow keys, undo it, then redo it" width="760">

</div>

Git's reflog can save you from almost any mistake, but nobody remembers the commands under pressure.
`git rewind` turns it into a one-keystroke safety net: pick what went wrong, see exactly what will change,
and know you can always come back.

## Install

```
pipx install git-rewind
```

> Not on PyPI yet? Install straight from GitHub:
> `pipx install git+https://github.com/rohan1-alt/git-rewind.git`
>
> No pipx? `pip install git-rewind` works too. Needs Python 3.8+ and Git. No other dependencies.

## Prefer clicking? Open the window

```
git rewind ui
```

A dark, clickable window opens (it runs only on your own computer): pick a step, see what changes, press Undo. Redo and restore points are one click away. No commands to remember.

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

Handy flags: `-y` skip confirmation, `-n 30` more history, `--pick N` for scripts, `--hard` to overwrite conflicting edits (still saved first).

## What makes it different

- **It never loses your work.** Before every undo it saves your branch *and* your whole working tree, including new untracked files.
- **Real redo.** Undo the undo, as many times as you like.
- **Plain English.** "You merged 'feature' into this branch", not `HEAD@{3}: merge feature: Merge made by the 'ort' strategy`.
- **Looks before it leaps.** Live preview, `--dry-run`, a warning if the commits are already pushed, and it refuses to run in the middle of a rebase or merge.
- **Finds what Git "lost".** Deleted branches, dropped commits, dropped stashes.
- **Zero dependencies, runs everywhere.** Linux, macOS and Windows, tested in CI.

## How it keeps your work safe

Restore points live under `refs/rewind/` in your repository. Creating one doesn't touch your branch,
your staging area or your files. If an undo would overwrite your uncommitted edits, `git rewind` stops and
tells you instead. The newest 100 restore points are kept automatically.

## FAQ

**`git rewind` says "not a git command" on Windows.**
Python's scripts folder isn't on your PATH. Install with `pipx install git-rewind` then run `pipx ensurepath`
and open a new terminal. Until then, `python -m git_rewind` always works.

**Can it undo things I already pushed?**
It can move your local branch back, but you would have to force-push. `git rewind` warns you; for shared
branches, `git revert` is the better tool.

**Can it recover something from months ago?**
Git eventually deletes unreferenced objects (around 90 days by default), so `lost` is for recent mistakes.

**Does it remember what was staged vs. unstaged?**
Restore points keep your files, but not the staged/unstaged split.

## Develop

```
pip install -e .
python -m unittest discover -s tests -v
```

Issues and pull requests are welcome.

## License

MIT, by Rohan Anand.
