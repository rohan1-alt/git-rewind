# Git Rewind for VS Code

Run **Git Rewind: Open Visual Timeline** from the command palette for a full editor tab. The tape controls browse history without moving the branch. Use the slider or the two arrow buttons. The graph button in the Recovery sidebar opens the same view. Select a revision, then choose **Compare** or **Open copy**. Refresh to update the captured HEAD.

Open **Git Rewind** in the Activity Bar, or run **Git Rewind: Refresh** from the command palette and click **Rewind** on the status bar. Requires desktop VS Code 1.85+, Git on PATH and a trusted folder. No account, remote service or npm install is needed.

## Recover one file

1. Expand **Local timeline** and choose a state before a deletion or reset. The timeline uses the last 50 HEAD reflog entries, including branch switches.
2. Select a file to compare its saved contents on the left with the committed HEAD captured at refresh on the right. File colors show changes from that earlier state to HEAD. Renames appear as a deletion and an addition.
3. Hover the file and click **Open Recovered Copy**. Save the untitled text wherever you want. No reset or checkout runs.

For a file open in your editor, click its history button or run **Git Rewind: Explore File History**. Pick one of the last 50 commits affecting that path and compare it with your live editor or open an unsaved copy. This mode does not follow renames. A deletion commit has no file, so pick an earlier one.

## Snapshots and widget

**Restore points** lists up to 100 local Git Rewind snapshots across branches. The camera and external-window buttons require the Git Rewind CLI on PATH in the extension host. Save editor buffers before a snapshot. Ignored files and separately staged versions are excluded. For whole-branch recovery use the desktop widget in a local workspace. A remote extension host may launch the widget on the remote machine.

Refresh after Git operations. The sidebar also refreshes on focus and when reopened. Open each repository as a workspace folder. Text previews support UTF-8 files up to 2 MiB. A revision lists up to 500 changed files, excluding submodules. A recovered copy is editor text, so saving can change encoding or line endings.

## Build from source

From this directory run `node --test test.js` with Node 20+, Git and Python 3.8+. Set PYTHON if needed. Run `python package.py` and choose **Extensions → … → Install from VSIX**. The local package is unsigned.
