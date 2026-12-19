"""Pick a wallpaper without typing a path: a tiny terminal file browser (+ optional native dialog)."""

from __future__ import annotations

import os
import string
from pathlib import Path
from typing import List, Optional

from . import paths, ui, validators

PAGE = 12


def _start_dir() -> Path:
    home = Path.home()
    for name in ("Pictures", "Downloads", "Desktop"):
        cand = home / name
        if cand.is_dir():
            return cand
    return home


def _drives() -> List[Path]:
    return [Path(f"{d}:\\") for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]


def _listing(folder: Path):
    exts = validators.supported_exts()
    dirs, files = [], []
    for entry in os.scandir(str(folder)):
        if entry.name.startswith("."):
            continue
        try:
            if entry.is_dir():
                dirs.append(Path(entry.path))
            elif entry.is_file() and Path(entry.name).suffix.lower() in exts:
                files.append(Path(entry.path))
        except OSError:
            continue
    key = lambda p: p.name.lower()  # noqa: E731
    return sorted(dirs, key=key), sorted(files, key=key)


def browse(start: Optional[Path] = None) -> Optional[str]:
    """Interactive picker. Returns the chosen file path, or None if cancelled."""
    folder = (start or _start_dir()).resolve()
    page = 0
    show_drives = False
    while True:
        if show_drives:
            dirs, files = _drives(), []
            title = "Drives"
        else:
            try:
                dirs, files = _listing(folder)
            except OSError:
                ui.sweet_error(
                    _Msg(
                        "I'm not allowed to open that folder.",
                        "Try another one - type .. to go back up.",
                    )
                )
                folder = folder.parent if folder.parent != folder else _start_dir()
                continue
            title = str(folder)

        items = list(dirs) + list(files)
        pages = max(1, (len(items) + PAGE - 1) // PAGE)
        page = min(page, pages - 1)
        chunk = items[page * PAGE:(page + 1) * PAGE]

        ui.section(f"Browse  {ui.dim(title)}")
        if not items:
            print("  " + ui.dim("(no folders or pictures here - type .. to go back)"))
        for i, p in enumerate(chunk, start=page * PAGE + 1):
            if p in dirs:
                label = ui.cyan("[" + ui.shorten(p.name or str(p), 48) + "]")
            else:
                label = ui.shorten(p.name, 50)
            print(f"  {ui.bold(str(i).rjust(3))}  {label}")
        print()
        nav = ["number = open/select", ".. = up", "~ = home"]
        if pages > 1:
            nav.append(f"n/p = next/prev page ({page + 1}/{pages})")
        if paths.is_windows():
            nav.append("d = drives")
        nav.append("q = cancel")
        print("  " + ui.dim("   ".join(nav)))

        try:
            raw = ui.ask("Your choice")
        except ui.Cancelled:
            return None
        low = raw.lower()

        if low in ("q", "quit", "c", "cancel", "exit"):
            return None
        if low == "n":
            page = min(page + 1, pages - 1)
            continue
        if low == "p":
            page = max(page - 1, 0)
            continue
        if low in ("..", "u", "up"):
            show_drives = False
            parent = folder.parent
            if parent == folder:
                if paths.is_windows():
                    show_drives = True
            else:
                folder = parent
            page = 0
            continue
        if low in ("~", "h", "home"):
            show_drives, folder, page = False, Path.home(), 0
            continue
        if low == "d" and paths.is_windows():
            show_drives, page = True, 0
            continue
        if raw.isdigit():
            n = int(raw)
            if 1 <= n <= len(items):
                chosen = items[n - 1]
                if chosen in dirs:
                    folder, page, show_drives = chosen, 0, False
                    continue
                return str(chosen)
            print("  " + ui.dim(f"There's no item {n} on this list."))
            continue
        if raw:
            typed = Path(validators.clean_user_path(raw))
            if typed.is_dir():
                folder, page, show_drives = typed.resolve(), 0, False
                continue
            if typed.is_file():
                return str(typed)
            print("  " + ui.dim("I couldn't find that - pick a number from the list, or type q to cancel."))


class _Msg:
    def __init__(self, message: str, hint: str):
        self.message = message
        self.hint = hint


def gui_pick() -> Optional[str]:
    """Open the operating system's own file dialog, if this computer has one available."""
    if paths.is_linux() and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return None
    try:
        import tkinter
        from tkinter import filedialog
    except Exception:
        return None
    try:
        root = tkinter.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        exts = " ".join("*" + e for e in validators.supported_exts())
        chosen = filedialog.askopenfilename(
            title="Choose a wallpaper",
            initialdir=str(_start_dir()),
            filetypes=[("Pictures", exts), ("All files", "*.*")],
        )
        root.destroy()
        return chosen or None
    except Exception:
        return None
