"""High-level actions (add / remove / edit / list). Shared by the menu and the sub-commands."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

from . import paths, schedule, store
from .errors import UserError
from .store import Config, Entry
from .timeutil import format_time


def entries_in_order(cfg: Config) -> List[Entry]:
    return schedule.ordered(cfg.entries)


def check_time_free(cfg: Config, minutes: int, ignore_id: str = "") -> None:
    for e in cfg.entries:
        if e.start == minutes and e.id != ignore_id:
            raise UserError(
                f"\"{e.name}\" already starts at {format_time(minutes)}.",
                hint="Two wallpapers can't change at the exact same time. Please pick another time.",
            )


def find(cfg: Config, ref: str) -> Entry:
    """Find a wallpaper by its list number (1, 2, ...) or by its id."""
    ref = (ref or "").strip()
    items = entries_in_order(cfg)
    if not items:
        raise UserError("There are no wallpapers yet.", hint="Add one first.")
    if ref.isdigit():
        n = int(ref)
        if 1 <= n <= len(items):
            return items[n - 1]
        raise UserError(
            f"There's no wallpaper number {n}.",
            hint=f"Pick a number between 1 and {len(items)}.",
        )
    for e in items:
        if e.id == ref:
            return e
    raise UserError(f"I couldn't find a wallpaper called \"{ref}\".", hint="Use the number from the list.")


def add_entry(cfg: Config, source: Path, minutes: int, name: str = "") -> Entry:
    """Copy `source` into RitikTheme's own folder (so moving the original can't break anything)."""
    check_time_free(cfg, minutes)
    eid = store.new_id()
    dest = paths.wallpapers_dir() / f"{eid}{source.suffix.lower()}"
    try:
        shutil.copy2(str(source), str(dest))
    except OSError as exc:
        raise UserError(
            "I couldn't save a copy of that wallpaper.",
            hint=f"Please check your free disk space and try again. ({exc.strerror or exc})",
        )
    entry = Entry(
        id=eid,
        name=(name or source.stem).strip()[:40] or "Wallpaper",
        path=str(dest),
        start=minutes,
        original=str(source),
    )
    cfg.entries.append(entry)
    try:
        store.save(cfg)
    except Exception:
        cfg.entries.remove(entry)
        _silent_remove(dest)
        raise
    return entry


def remove_entry(cfg: Config, entry: Entry) -> None:
    cfg.entries = [e for e in cfg.entries if e.id != entry.id]
    store.save(cfg)
    _silent_remove(Path(entry.path))


def set_time(cfg: Config, entry: Entry, minutes: int) -> None:
    check_time_free(cfg, minutes, ignore_id=entry.id)
    entry.start = minutes
    store.save(cfg)


def _silent_remove(p: Path) -> None:
    try:
        if p.parent == paths.wallpapers_dir():
            p.unlink()
    except OSError:
        pass
