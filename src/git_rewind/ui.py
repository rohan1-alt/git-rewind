"""Terminal helpers for git-rewind: colour, symbols and an arrow-key picker.

Standard library only. Everything degrades gracefully: no colour when piped or
when NO_COLOR is set, ASCII symbols on terminals without UTF-8, and a plain
numbered prompt when the terminal can't do keypresses.
"""

import contextlib
import os
import shutil
import sys

COLOR = False
S = {}

_UNICODE = {"pointer": "❯", "dot": "●", "bar": "│", "rule": "─", "mid": "·",
            "minus": "−", "plus": "+", "arrows": "↑/↓", "ellipsis": "…", "warn": "!"}
_ASCII = {"pointer": ">", "dot": "*", "bar": "|", "rule": "-", "mid": "-",
          "minus": "-", "plus": "+", "arrows": "up/down", "ellipsis": "...", "warn": "!"}


def _enable_windows_ansi():
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel = ctypes.windll.kernel32
        handle = kernel.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def init(stream=None):
    """Detect colour / unicode support. Safe to call more than once."""
    global COLOR
    stream = stream or sys.stdout
    try:
        stream.reconfigure(errors="replace")
    except Exception:
        pass
    COLOR = (not os.environ.get("NO_COLOR")) and hasattr(stream, "isatty") and stream.isatty()
    enc = (getattr(stream, "encoding", None) or "").lower()
    S.clear()
    S.update(_UNICODE if "utf" in enc else _ASCII)
    _enable_windows_ansi()


init()


def paint(text, code):
    return "\033[%sm%s\033[0m" % (code, text) if COLOR else text


def bold(t): return paint(t, "1")
def dim(t): return paint(t, "90")
def red(t): return paint(t, "31")
def green(t): return paint(t, "32")
def yellow(t): return paint(t, "33")
def magenta(t): return paint(t, "35")
def cyan(t): return paint(t, "36")


def clip(text, n):
    """Shorten plain text to n characters (call BEFORE adding colour)."""
    if len(text) <= n:
        return text
    e = S.get("ellipsis", "...")
    return text[:max(0, n - len(e))] + e


# ---------- keyboard ----------
def can_interact():
    if os.environ.get("TERM") == "dumb":
        return False
    try:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            return False
    except Exception:
        return False
    try:
        if os.name == "nt":
            import msvcrt  # noqa: F401
        else:
            import termios, tty, select  # noqa: F401
    except ImportError:
        return False
    return True


def _simple_key(ch):
    if ch in ("\r", "\n"):
        return "enter"
    if ch in ("q", "Q", "\x03"):
        return "quit"
    if ch in ("k", "K"):
        return "up"
    if ch in ("j", "J"):
        return "down"
    return "other"


class KeyReader:
    """Context manager that reads single keypresses on Windows and Unix."""

    def __enter__(self):
        self._old = None
        if os.name != "nt":
            import termios, tty
            self._fd = sys.stdin.fileno()
            self._old = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
        return self

    def __exit__(self, *exc):
        if self._old is not None:
            import termios
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old)

    def read(self):
        if os.name == "nt":
            import msvcrt
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                return {"H": "up", "P": "down"}.get(msvcrt.getwch(), "other")
            return _simple_key(ch)
        import select
        ch = os.read(self._fd, 1).decode("utf-8", "ignore")
        if ch == "\x1b":
            if select.select([self._fd], [], [], 0.05)[0]:
                rest = os.read(self._fd, 2).decode("utf-8", "ignore")
                return {"[A": "up", "[B": "down", "OA": "up", "OB": "down"}.get(rest, "other")
            return "quit"
        return _simple_key(ch)


# ---------- picker ----------
def pick(count, row, preview, footer, read=None, out=None, rows=None):
    """Arrow-key list with a live preview underneath.

    row(i, selected, width) -> str, preview(i, width) -> [str].
    Returns the chosen index, or None if the user quit. The frame is erased on exit.
    """
    out = out or sys.stdout
    rows = rows or shutil.get_terminal_size((80, 24)).lines
    visible = min(count, max(3, rows - 14))
    state = {"drawn": 0}

    def frame(i):
        width = max(40, shutil.get_terminal_size((80, 24)).columns - 2)
        top = max(0, min(i - visible // 2, count - visible))
        lines = [row(n, n == i, width) for n in range(top, top + visible)]
        lines += [""] + list(preview(i, width)) + [""]
        tail = "  (%d/%d)" % (i + 1, count) if count > visible else ""
        lines.append(footer + dim(tail))
        return lines

    def draw(lines):
        if state["drawn"]:
            out.write("\033[%dA" % state["drawn"])
        for ln in lines:
            out.write("\r\033[2K" + ln + "\n")
        extra = state["drawn"] - len(lines)
        if extra > 0:
            out.write("\r\033[2K\n" * extra)
            out.write("\033[%dA" % extra)
        state["drawn"] = len(lines)
        out.flush()

    def erase():
        n = state["drawn"]
        if n:
            out.write("\033[%dA" % n)
            out.write("\r\033[2K\n" * n)
            out.write("\033[%dA" % n)
            out.flush()
        state["drawn"] = 0

    i = 0
    out.write("\033[?25l")
    try:
        with contextlib.ExitStack() as stack:
            if read is None:
                read = stack.enter_context(KeyReader()).read
            draw(frame(i))
            while True:
                key = read()
                if key == "up":
                    i = (i - 1) % count
                elif key == "down":
                    i = (i + 1) % count
                elif key == "enter":
                    erase()
                    return i
                elif key == "quit":
                    erase()
                    return None
                else:
                    continue
                draw(frame(i))
    finally:
        out.write("\033[?25h")
        out.flush()
