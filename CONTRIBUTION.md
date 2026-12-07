# Contributing to git-rewind

Bug reports, documentation fixes, and code changes are welcome. Recovery bugs are especially helpful when someone else can recreate the repository state using a few Git commands.

## Set up a checkout

Fork the repository on GitHub, clone your fork, then run these commands from the repository root. You'll need Python 3.8 or newer and Git 2.28 or newer to run the tests, which use `git init -b`.

```sh
git switch -c my-change
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\Activate.ps1` in Windows PowerShell. Then install the checkout and run the suite.

```sh
python -m pip install -e .
git rewind --version
python -m unittest discover -s tests -v
```

The tests use disposable Git repositories. For a manual undo or restore, use a scratch repository with at least two commits. Start with `git rewind --last --dry-run` to inspect the plan.

## Make a change

Git operations and restore points live in `src/git_rewind/core.py`. The CLI and terminal picker live in `cli.py` and `ui.py` in the same directory. The local web server lives in `webui.py`, and its browser interface lives in `_page.py`.

For recovery changes, add a regression case under `tests/`. Check the branch position and the contents of affected files before and after undo or redo. Include staged or untracked files when they matter to the case. Keep runtime code compatible with the project's standard-library-only design.

## Report a bug or open a pull request

In a [bug report](https://github.com/rohan1-alt/git-rewind/issues), include your OS, Python and Git versions, the git-rewind version, the steps in a scratch repository, and the expected and actual results. Use sample filenames and commit messages so others can share the example.

Open a pull request from your branch into `main`. Describe the change, link any related issue, and list the checks you ran. For picker or web UI changes, include a screenshot or terminal example when it helps reviewers verify the behavior.
