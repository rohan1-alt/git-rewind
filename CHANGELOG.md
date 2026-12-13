# Changelog

## 0.5.1
- Extension redesign: aurora background, glass cards, timeline rail, loading shimmer, rewind animation, guided token setup.

## 0.5.0
- New browser extension (Edge/Chrome) to rewind a branch on GitHub from a pop-up, with automatic backup branches and undo.

## 0.4.1
- Redesigned `git rewind ui`: app-style layout, visual timeline showing which steps get undone, stat tiles and keyboard shortcuts.

## 0.4.0
- `git rewind ui`: a clickable window for undo, redo and restore points. Local only, protected by a random token.

## 0.3.0
- New interactive picker: choose a step with the arrow keys and see a live preview of what will change.
- `git rewind lost --deep` finds dropped stashes and long-orphaned commits.
- `git rewind show N` and `git rewind prune`; old restore points are cleaned up automatically.
- git-rewind's own moves are labelled in the timeline.
- Works with `NO_COLOR`, plain terminals and non-UTF-8 consoles (falls back to ASCII).

## 0.2.0
- Plain-English timeline, restore points that include untracked files, real `redo`,
  pushed-commit warnings, and `lost` for deleted branches.

## 0.1.0
- First prototype.
