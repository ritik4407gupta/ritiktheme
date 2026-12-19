"""Where RitikTheme keeps its files, per operating system."""

from __future__ import annotations

import os
import sys
from pathlib import Path

DIR_NAME = "RitikTheme"


def is_windows() -> bool:
    return sys.platform.startswith("win")


def is_mac() -> bool:
    return sys.platform == "darwin"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def config_dir() -> Path:
    override = os.environ.get("RITIKTHEME_HOME")
    if override:
        base = Path(override).expanduser()
    elif is_windows():
        root = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        base = Path(root) / DIR_NAME
    elif is_mac():
        base = Path.home() / "Library" / "Application Support" / DIR_NAME
    else:
        root = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        base = Path(root) / "ritiktheme"
    base.mkdir(parents=True, exist_ok=True)
    return base


def config_file() -> Path:
    return config_dir() / "config.json"


def pid_file() -> Path:
    return config_dir() / "scheduler.pid"


def log_file() -> Path:
    return config_dir() / "ritiktheme.log"


def wallpapers_dir() -> Path:
    d = config_dir() / "wallpapers"
    d.mkdir(parents=True, exist_ok=True)
    return d


def package_parent() -> str:
    """Folder that contains the `ritiktheme` package (so background jobs can import it)."""
    return str(Path(__file__).resolve().parent.parent)
