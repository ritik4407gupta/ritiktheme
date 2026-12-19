"""Settings storage: one small JSON file, written atomically so it is never half-written."""

from __future__ import annotations

import json
import os
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import List

from . import paths
from .errors import StoreError


@dataclass
class Entry:
    id: str
    name: str
    path: str            # the private copy RitikTheme keeps (always exists unless deleted by hand)
    start: int           # minutes since midnight
    original: str = ""   # where the user originally picked it from (for display only)


@dataclass
class Config:
    entries: List[Entry] = field(default_factory=list)
    enabled: bool = False        # run automatically at login
    version: int = 1


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def _parse(data: dict) -> Config:
    entries = []
    for item in data.get("entries", []):
        try:
            start = int(item["start"])
            if not 0 <= start < 1440:
                continue
            entries.append(
                Entry(
                    id=str(item["id"]),
                    name=str(item.get("name") or "Wallpaper"),
                    path=str(item["path"]),
                    start=start,
                    original=str(item.get("original", "")),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return Config(entries=entries, enabled=bool(data.get("enabled", False)))


def load() -> Config:
    """Read settings. Returns an empty config if none exist yet.

    A temporarily unreadable file raises StoreError (callers keep their old copy).
    A truly corrupt file is moved aside to config.json.bad and we start fresh.
    """
    p = paths.config_file()
    if not p.exists():
        return Config()
    last_err = None
    for _ in range(4):
        try:
            text = p.read_text(encoding="utf-8")
            break
        except OSError as exc:  # e.g. Windows briefly locks the file during a swap
            last_err = exc
            time.sleep(0.05)
    else:
        raise StoreError(f"could not read settings: {last_err}")
    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except ValueError:
        try:
            os.replace(str(p), str(p) + ".bad")
        except OSError:
            pass
        return Config()
    return _parse(data)


def save(cfg: Config) -> None:
    p = paths.config_file()
    payload = {
        "version": cfg.version,
        "enabled": cfg.enabled,
        "entries": [asdict(e) for e in cfg.entries],
    }
    fd, tmp = tempfile.mkstemp(prefix="config.", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        last_err = None
        for _ in range(8):
            try:
                os.replace(tmp, str(p))
                return
            except OSError as exc:
                last_err = exc
                time.sleep(0.05)
        raise StoreError(f"could not save settings: {last_err}")
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
