"""Set the desktop wallpaper on Windows, macOS and Linux (XFCE, GNOME, Cinnamon, MATE, KDE, ...)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, List

from . import paths
from .errors import WallpaperError


# --------------------------------------------------------------------------- helpers
def _run(cmd: List[str], timeout: int = 20) -> bool:
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _out(cmd: List[str], timeout: int = 10) -> str:
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
        if res.returncode == 0:
            return res.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


# --------------------------------------------------------------------------- Windows
def _set_windows(path: str) -> bool:
    import ctypes

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, "10")  # Fill
            winreg.SetValueEx(key, "TileWallpaper", 0, winreg.REG_SZ, "0")
    except Exception:
        pass  # style is a nicety; the wallpaper itself is what matters

    SPI_SETDESKWALLPAPER = 20
    SPIF_UPDATEINIFILE_SENDCHANGE = 3
    ok = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(Path(path)), SPIF_UPDATEINIFILE_SENDCHANGE
    )
    return bool(ok)


# --------------------------------------------------------------------------- macOS
def _set_mac(path: str) -> bool:
    esc = path.replace("\\", "\\\\").replace('"', '\\"')
    scripts = (
        f'tell application "System Events" to tell every desktop to set picture to POSIX file "{esc}"',
        f'tell application "Finder" to set desktop picture to POSIX file "{esc}"',
    )
    return any(_run(["osascript", "-e", s]) for s in scripts)


# --------------------------------------------------------------------------- Linux
def _desktop_name() -> str:
    return (
        os.environ.get("XDG_CURRENT_DESKTOP", "") + ":" + os.environ.get("DESKTOP_SESSION", "")
    ).lower()


def _xfce(path: str) -> bool:
    if not shutil.which("xfconf-query"):
        return False
    listing = _out(["xfconf-query", "-c", "xfce4-desktop", "-l"])
    props = [
        ln.strip()
        for ln in listing.splitlines()
        if re.match(r"^/backdrop/screen\d+/monitor[^/]+/workspace\d+/last-image$", ln.strip())
    ]
    if not props:
        props = ["/backdrop/screen0/monitor0/workspace0/last-image"]
    results = [
        _run(["xfconf-query", "-c", "xfce4-desktop", "-p", p, "-n", "-t", "string", "-s", path])
        for p in props
    ]
    return any(results)


def _gsettings(schema: str, key: str, value: str) -> bool:
    return bool(shutil.which("gsettings")) and _run(["gsettings", "set", schema, key, value])


def _gnome(path: str) -> bool:
    uri = Path(path).as_uri()
    a = _gsettings("org.gnome.desktop.background", "picture-uri", uri)
    _gsettings("org.gnome.desktop.background", "picture-uri-dark", uri)  # newer GNOME only
    _gsettings("org.gnome.desktop.background", "picture-options", "zoom")
    return a


def _cinnamon(path: str) -> bool:
    uri = Path(path).as_uri()
    a = _gsettings("org.cinnamon.desktop.background", "picture-uri", uri)
    _gsettings("org.cinnamon.desktop.background", "picture-options", "zoom")
    return a


def _mate(path: str) -> bool:
    return _gsettings("org.mate.background", "picture-filename", path)


def _kde(path: str) -> bool:
    for tool in ("plasma-apply-wallpaperimage",):
        if shutil.which(tool) and _run([tool, path]):
            return True
    return False


def _sway(path: str) -> bool:
    return bool(shutil.which("swaymsg")) and _run(["swaymsg", "output", "*", "bg", path, "fill"])


def _pcmanfm(path: str) -> bool:
    for tool in ("pcmanfm-qt", "pcmanfm"):
        if shutil.which(tool) and _run([tool, "--set-wallpaper", path, "--wallpaper-mode=fit"]):
            return True
    return False


def _feh(path: str) -> bool:
    return bool(shutil.which("feh")) and _run(["feh", "--bg-fill", path])


def _nitrogen(path: str) -> bool:
    return bool(shutil.which("nitrogen")) and _run(["nitrogen", "--set-zoom-fill", "--save", path])


def _linux_attempts() -> List[Callable[[str], bool]]:
    """Which methods to try, in order.

    When the desktop is positively identified we ONLY use that desktop's own method (plus
    generic tools such as feh). Trying other desktops' settings databases is dangerous: e.g.
    `gsettings set` "succeeds" even when no GNOME is running, which would fake a success
    while the real desktop (still starting up at login) hasn't been changed yet.
    """
    tokens = [t for t in re.split(r"[:;,\s]+", _desktop_name()) if t]

    def has(*names: str) -> bool:
        return any(n in tok for tok in tokens for n in names)

    specific: List[Callable[[str], bool]] = []
    if has("xfce"):
        specific.append(_xfce)
    if has("cinnamon"):
        specific.append(_cinnamon)
    if has("mate"):
        specific.append(_mate)
    if has("kde", "plasma"):
        specific.append(_kde)
    if has("gnome", "unity", "budgie", "pop", "ubuntu", "deepin", "pantheon"):
        specific.append(_gnome)
    if has("sway"):
        specific.append(_sway)
    if has("lxqt", "lxde"):
        specific.append(_pcmanfm)

    if specific:
        return specific + [_feh, _nitrogen]
    # Unknown desktop / window manager: try everything we know.
    return [_xfce, _cinnamon, _mate, _kde, _gnome, _sway, _pcmanfm, _feh, _nitrogen]


def _set_linux(path: str) -> bool:
    return any(fn(path) for fn in _linux_attempts())


# --------------------------------------------------------------------------- public API
def backend_name() -> str:
    if os.environ.get("RITIKTHEME_BACKEND") == "dummy":
        return "dummy (testing)"
    if paths.is_windows():
        return "Windows (SystemParametersInfo)"
    if paths.is_mac():
        return "macOS (AppleScript)"
    d = os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "unknown desktop"
    return f"Linux ({d})"


def set_wallpaper(path: str) -> None:
    """Apply `path` as the wallpaper. Raises WallpaperError when it didn't work."""
    path = str(Path(path).resolve())
    if not os.path.isfile(path):
        raise WallpaperError(f"wallpaper file is missing: {path}")

    if os.environ.get("RITIKTHEME_BACKEND") == "dummy":
        (paths.config_dir() / "current_wallpaper.txt").write_text(path, encoding="utf-8")
        return

    try:
        if paths.is_windows():
            ok = _set_windows(path)
        elif paths.is_mac():
            ok = _set_mac(path)
        else:
            ok = _set_linux(path)
    except Exception as exc:  # never let a backend crash the scheduler
        raise WallpaperError(f"{type(exc).__name__}: {exc}") from exc

    if not ok:
        raise WallpaperError(
            f"{backend_name()} refused the change. Is a desktop session running?"
        )
