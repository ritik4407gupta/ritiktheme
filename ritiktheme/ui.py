"""Pretty terminal output: colours, banner, panels, tables. Degrades gracefully everywhere."""

from __future__ import annotations

import os
import sys
import textwrap
from typing import List, Optional

from . import __version__, paths


class Cancelled(Exception):
    """The user pressed Ctrl+C / Ctrl+D at a prompt."""


def _tty() -> bool:
    try:
        return bool(sys.stdout) and sys.stdout.isatty()
    except Exception:
        return False


def _enable_windows_ansi() -> bool:
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_ulong()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def _setup_streams() -> None:
    """Make sure emoji / box characters can never crash printing."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


def _can_unicode() -> bool:
    enc = getattr(sys.stdout, "encoding", None) or ""
    try:
        "╭─╮│╰╯●✔✿→".encode(enc or "ascii")
        return True
    except (UnicodeEncodeError, LookupError):
        return False


_setup_streams()
USE_COLOR = (
    _tty()
    and not os.environ.get("NO_COLOR")
    and os.environ.get("TERM", "") != "dumb"
    and (not paths.is_windows() or _enable_windows_ansi() or "WT_SESSION" in os.environ)
)
UNI = _can_unicode()

WIDTH = 70


def _c(text: str, *codes: str) -> str:
    if not USE_COLOR:
        return text
    return f"\x1b[{';'.join(codes)}m{text}\x1b[0m"


def bold(t: str) -> str: return _c(t, "1")
def dim(t: str) -> str: return _c(t, "2")
def cyan(t: str) -> str: return _c(t, "96")
def green(t: str) -> str: return _c(t, "92")
def yellow(t: str) -> str: return _c(t, "93")
def red(t: str) -> str: return _c(t, "91")
def magenta(t: str) -> str: return _c(t, "95")


# symbols with ASCII fallbacks
DOT = "●" if UNI else "*"
TICK = "✔" if UNI else "+"
CROSS = "✘" if UNI else "x"
ARROW = "→" if UNI else "->"
FLOWER = "✿" if UNI else "*"
SUN = "☀" if UNI else "(day)"
MOON = "☾" if UNI else "(night)"
POINTER = "›" if UNI else ">"

_BOX = (
    {"tl": "╭", "tr": "╮", "bl": "╰", "br": "╯", "h": "─", "v": "│"}
    if UNI
    else {"tl": "+", "tr": "+", "bl": "+", "br": "+", "h": "-", "v": "|"}
)


def _vlen(s: str) -> int:
    """Visible length (ignores colour codes)."""
    out, skip = 0, False
    for ch in s:
        if ch == "\x1b":
            skip = True
        elif skip:
            if ch == "m":
                skip = False
        else:
            out += 1
    return out


def clear() -> None:
    if USE_COLOR:
        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.flush()


def say(text: str = "") -> None:
    print(text)


def banner(subtitle: str = "Day & Night wallpapers, on autopilot") -> None:
    b = _BOX
    inner = WIDTH - 2
    title = "R i t i k T h e m e" if UNI else "RitikTheme"
    print()
    print("  " + cyan(b["tl"] + b["h"] * inner + b["tr"]))
    for line, style in ((title, lambda t: bold(cyan(t))), (subtitle, dim), (f"v{__version__}", dim)):
        pad = inner - len(line)
        left = pad // 2
        print("  " + cyan(b["v"]) + " " * left + style(line) + " " * (pad - left) + cyan(b["v"]))
    print("  " + cyan(b["bl"] + b["h"] * inner + b["br"]))


def panel(title: str, lines: List[str], color=cyan, hint: Optional[str] = None) -> None:
    b = _BOX
    inner = WIDTH - 4
    body: List[str] = []
    for ln in lines:
        for sub in (ln.split("\n") if ln else [""]):
            wrapped = textwrap.wrap(sub, inner, replace_whitespace=False) or [""]
            body.extend(w.rstrip() for w in wrapped)
    if hint:
        body.append("")
        for sub in textwrap.wrap(hint, inner) or [""]:
            body.append(sub)
    head = f" {title} "
    print("  " + color(b["tl"] + b["h"]) + bold(color(head)) + color(b["h"] * max(1, WIDTH - 3 - len(head)) + b["tr"]))
    for ln in body:
        print("  " + color(b["v"]) + " " + ln + " " * max(0, inner - _vlen(ln)) + " " + color(b["v"]))
    print("  " + color(b["bl"] + b["h"] * (WIDTH - 2) + b["br"]))


def ok(message: str, lines: Optional[List[str]] = None) -> None:
    panel(f"{TICK} Done", [message] + (lines or []), green)


def info(message: str) -> None:
    print(f"  {cyan(DOT)} {message}")


def warn(message: str, hint: Optional[str] = None) -> None:
    panel(f"{FLOWER} Heads up", [message], yellow, hint)


def sweet_error(err) -> None:
    """Friendly error panel for a UserError (or any message string)."""
    message = getattr(err, "message", None) or str(err)
    hint = getattr(err, "hint", None)
    panel(f"{FLOWER} Oops!", [message], magenta, hint)


def section(title: str) -> None:
    print()
    print("  " + bold(title))
    print("  " + dim(_BOX["h"] * (WIDTH - 2)))


# ---------------------------------------------------------------- prompts
def ask(label: str, default: Optional[str] = None) -> str:
    suffix = f" [{default}]" if default else ""
    print(f"  {label}{dim(suffix)}")
    try:
        value = input(f"  {cyan(POINTER)} ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise Cancelled()
    return value if value else (default or "")


def confirm(label: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        ans = ask(f"{label} ({hint})").lower()
        if not ans:
            return default
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        print(f"  {dim('Please answer y or n.')}")


def pause() -> None:
    try:
        input(f"\n  {dim('Press Enter to continue...')}")
    except (EOFError, KeyboardInterrupt):
        print()


# ---------------------------------------------------------------- table
def table(headers: List[str], rows: List[List[str]], aligns: Optional[List[str]] = None) -> None:
    widths = [max(_vlen(h), *(_vlen(r[i]) for r in rows)) if rows else _vlen(h) for i, h in enumerate(headers)]
    aligns = aligns or ["l"] * len(headers)

    def fmt(cells: List[str], head: bool = False) -> str:
        out = []
        for i, c in enumerate(cells):
            pad = widths[i] - _vlen(c)
            cell = c + " " * pad if aligns[i] == "l" else " " * pad + c
            out.append(bold(cell) if head else cell)
        return "  " + "  ".join(out)

    print(fmt(headers, head=True))
    print("  " + dim("  ".join(_BOX["h"] * w for w in widths)))
    for r in rows:
        print(fmt(r))


def shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + ("…" if UNI else "~")
