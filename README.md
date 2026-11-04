# git-rewind

**Undo almost anything in Git, without ever losing work.**

Most Git undo tools just run `git reset` for you. `git rewind` is built around one promise:
*whatever you do, you can get back to how things were a minute ago.*

```
$ git rewind

What happened on 'main' (newest first):

   0  a05bb9e  You committed: "add login page"            2 minutes ago   <- latest
   1  2b79ab3  You merged 'feature' into this branch      1 hour ago
   2  9c41e0d  You rebased this branch                    3 hours ago

Which step do you want to undo? 1

Plan: undo this step -> You merged 'feature' into this branch
  Branch goes back to 9c41e0d.
  - a05bb9e add login page
  - 7d3f2aa Merge branch 'feature'

Go ahead? [y/N]: y
Done. Changed your mind?  git rewind redo
```

## Why not just use reflog (or another undo tool)?

| | `git reflog` + `reset` | other undo tools | **git-rewind** |
|---|:-:|:-:|:-:|
| Plain-English history | no | rarely | **yes** |
| Saves uncommitted + untracked files first | no | no | **yes** |
| Real redo ("undo the undo") | manual | rarely | **yes** |
| Warns if commits were already pushed | no | no | **yes** |
| Refuses to run mid-rebase / mid-merge | no | no | **yes** |
| Rescue deleted branches | manual | rarely | **`git rewind lost`** |
| Automated tests on Linux, macOS, Windows | n/a | varies | **yes** |

## Install

```
pip install git-rewind
```

Because the command is called `git-rewind`, Git lets you type `git rewind`.
Needs Python 3.8+ and Git. No other dependencies.

## Commands

| Command | What it does |
|---|---|
| `git rewind` | Pick a recent step and undo it |
| `git rewind --last` | Undo the latest step right away |
| `git rewind --dry-run` | Show exactly what would happen, change nothing |
| `git rewind redo` | Undo the undo |
| `git rewind snapshot -m "before experiment"` | Save a restore point of your branch and files now |
| `git rewind points` | List restore points |
| `git rewind restore 2` | Go back to restore point number 2 |
| `git rewind lost` | Find and rescue deleted branches and dropped commits |

Useful flags: `-y` skip confirmation, `-n 30` show more history, `--pick N` undo step N (for scripts),
`--hard` overwrite uncommitted changes that conflict (they are still saved first).

## How it keeps your work safe

Before every undo, `git rewind` saves your branch position **and your entire working tree**
(including new, untracked files) as a hidden restore point under `refs/rewind/`.
It does this without touching your branch, your staging area or your files.
If something would overwrite your edits, it stops and tells you instead.

## Good to know

- Restore points keep your files but not what was staged vs. unstaged.
- Restore points work per branch. If you are on another branch, switch first.
- Undoing commits you already pushed means you would have to force-push; `git rewind` warns you,
  and `git revert` is the better tool for shared branches.
- Git eventually deletes unreferenced objects (about 90 days by default), so `lost` is for recent mistakes.

## Develop

```
pip install -e .
python -m unittest discover -s tests -v
```

## License

MIT
