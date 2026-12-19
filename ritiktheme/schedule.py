"""Pure schedule maths. No I/O except checking that a file exists."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .store import Entry


def ordered(entries: List[Entry]) -> List[Entry]:
    return sorted(entries, key=lambda e: (e.start, e.name.lower(), e.id))


def minute_of_day(now: datetime) -> int:
    return now.hour * 60 + now.minute


def active_index(entries: List[Entry], minute: int) -> Optional[int]:
    """Index (in ordered list) of the wallpaper that should be showing at `minute`.

    The newest start time that has already passed wins. Before the first start of the
    day, the last wallpaper of the previous day is still showing (wrap-around).
    """
    items = ordered(entries)
    if not items:
        return None
    idx = len(items) - 1
    for i, e in enumerate(items):
        if e.start <= minute:
            idx = i
    return idx


def active_entry(entries: List[Entry], minute: int) -> Optional[Entry]:
    idx = active_index(entries, minute)
    return None if idx is None else ordered(entries)[idx]


def usable_entry(entries: List[Entry], minute: int) -> Optional[Entry]:
    """Like active_entry, but if that file has vanished fall back to the closest earlier one."""
    items = ordered(entries)
    idx = active_index(entries, minute)
    if idx is None:
        return None
    for step in range(len(items)):
        cand = items[(idx - step) % len(items)]
        if os.path.isfile(cand.path):
            return cand
    return None


def next_change(entries: List[Entry], now: datetime) -> Optional[Tuple[Entry, datetime]]:
    """The next moment the wallpaper will switch, or None if there is nothing to switch to."""
    items = ordered(entries)
    if len(items) < 2:
        return None
    m = minute_of_day(now)
    for e in items:
        if e.start > m:
            return e, _at(now, e.start, 0)
    return items[0], _at(now, items[0].start, 1)


def _at(now: datetime, minutes: int, add_days: int) -> datetime:
    base = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=add_days)
    return base + timedelta(minutes=minutes)


def span_end(entries: List[Entry], entry: Entry) -> Optional[int]:
    """Start minute of whichever wallpaper follows `entry` (None if it is the only one)."""
    items = ordered(entries)
    if len(items) < 2:
        return None
    i = [e.id for e in items].index(entry.id)
    return items[(i + 1) % len(items)].start
