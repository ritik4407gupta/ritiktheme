"""Start RitikTheme automatically when you log in (Linux, macOS and Windows)."""

from __future__ import annotations

import os
import plistlib
import sys
from pathlib import Path
from typing import List

from . import paths
from .errors import UserError

MAC_LABEL = "com.ritiktheme.agent"


def background_python() -> str:
    """The interpreter to launch in the background (pythonw.exe on Windows = no console window)."""
    exe = sys.executable
    if paths.is_windows():
        pyw = Path(exe).with_name("pythonw.exe")
        if pyw.exists():
            return str(pyw)
    return exe


def run_command(login: bool = True) -> List[str]:
    cmd = [background_python(), "-m", "ritiktheme", "run"]
    if login:
        cmd.append("--login")
    return cmd


def background_env() -> dict:
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = paths.package_parent() + (os.pathsep + existing if existing else "")
    return env


# --------------------------------------------------------------------------- Linux
def _linux_file() -> Path:
    root = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(root) / "autostart" / "ritiktheme.desktop"


def _desktop_quote(arg: str) -> str:
    esc = (
        arg.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("`", "\\`")
        .replace("$", "\\$")
        .replace("%", "%%")
    )
    return f'"{esc}"'


def _enable_linux() -> None:
    f = _linux_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    args = ["env", f"PYTHONPATH={paths.package_parent()}"] + run_command()
    exec_line = " ".join(_desktop_quote(a) for a in args)
    f.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=RitikTheme\n"
        "Comment=Day and night wallpaper scheduler\n"
        f"Exec={exec_line}\n"
        "Terminal=false\n"
        "Hidden=false\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-GNOME-Autostart-Delay=0\n"
        "StartupNotify=false\n",
        encoding="utf-8",
    )


# --------------------------------------------------------------------------- macOS
def _mac_file() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{MAC_LABEL}.plist"


def _enable_mac() -> None:
    f = _mac_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "Label": MAC_LABEL,
        "ProgramArguments": run_command(),
        "RunAtLoad": True,
        "EnvironmentVariables": {"PYTHONPATH": paths.package_parent()},
        "StandardOutPath": str(paths.config_dir() / "launchd.out.log"),
        "StandardErrorPath": str(paths.config_dir() / "launchd.err.log"),
        "ProcessType": "Interactive",
        "LimitLoadToSessionType": "Aqua",
    }
    with open(str(f), "wb") as fh:
        plistlib.dump(data, fh)


# --------------------------------------------------------------------------- Windows
def _win_file() -> Path:
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "RitikTheme.vbs"


def _vbs_quote(text: str) -> str:
    return '"' + text.replace('"', '""') + '"'


def _enable_windows() -> None:
    f = _win_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    cmd = " ".join(_vbs_quote(a) if (" " in a or a.endswith(".exe")) else a for a in run_command())
    body = (
        'Set sh = CreateObject("WScript.Shell")\r\n'
        f'sh.Environment("Process")("PYTHONPATH") = {_vbs_quote(paths.package_parent())}\r\n'
        f"sh.Run {_vbs_quote(cmd)}, 0, False\r\n"
    )
    with open(str(f), "w", encoding="utf-16", newline="") as fh:
        fh.write(body)


# --------------------------------------------------------------------------- public API
def _file() -> Path:
    if paths.is_windows():
        return _win_file()
    if paths.is_mac():
        return _mac_file()
    return _linux_file()


def is_enabled() -> bool:
    return _file().exists()


def enable() -> None:
    try:
        if paths.is_windows():
            _enable_windows()
        elif paths.is_mac():
            _enable_mac()
        else:
            _enable_linux()
    except OSError as exc:
        raise UserError(
            "I couldn't set up auto-start.",
            hint=f"Your system said: {exc.strerror or exc}. "
                 "The scheduler still works - just start it yourself after you log in.",
        )


def disable() -> None:
    try:
        _file().unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise UserError(
            "I couldn't remove the auto-start entry.",
            hint=f"Please delete this file by hand: {_file()}  ({exc.strerror or exc})",
        )
