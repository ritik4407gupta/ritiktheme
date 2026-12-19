"""The background scheduler loop.

Design goals: apply the right wallpaper immediately on start, switch exactly on the minute,
survive laptop sleep / clock changes, never crash, and notice new wallpapers without a restart.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import signal
import threading
import time
from datetime import datetime
from typing import Optional, Tuple

from . import lock, paths, schedule, store, wallpaper
from .errors import StoreError, WallpaperError

MAX_SLEEP = 15.0          # never sleep longer than this -> wake-from-sleep is noticed fast
LOGIN_RETRIES = (2, 5, 10, 20, 40)  # re-apply after login: the desktop may still be starting

log = logging.getLogger("ritiktheme")


def _setup_logging() -> None:
    log.setLevel(logging.INFO)
    if log.handlers:
        return
    handler = logging.handlers.RotatingFileHandler(
        str(paths.log_file()), maxBytes=200_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)s  %(message)s"))
    log.addHandler(handler)


def apply_now(cfg: Optional[store.Config] = None, now: Optional[datetime] = None):
    """Apply whatever wallpaper belongs to this moment. Returns the Entry, or None."""
    cfg = cfg or store.load()
    now = now or datetime.now()
    entry = schedule.usable_entry(cfg.entries, schedule.minute_of_day(now))
    if entry is None:
        return None
    wallpaper.set_wallpaper(entry.path)
    return entry


def run(login: bool = False) -> int:
    _setup_logging()
    if not lock.acquire():
        log.info("another scheduler is already running - exiting")
        return 0

    stop = threading.Event()

    def _handle(signum, _frame):
        log.info("stop requested (signal %s)", signum)
        stop.set()

    for name in ("SIGTERM", "SIGINT", "SIGBREAK", "SIGHUP"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, _handle if name != "SIGHUP" else signal.SIG_IGN)
        except (ValueError, OSError):
            pass

    log.info("scheduler started (pid %s, login=%s, backend=%s)", os.getpid(), login, wallpaper.backend_name())
    started = time.monotonic()
    retry_marks = [started + s for s in LOGIN_RETRIES] if login else []

    cfg = store.Config()
    last_key: Optional[Tuple[str, float]] = None
    last_error = ""
    last_wall = time.time()

    try:
        while not stop.is_set():
            now = datetime.now()
            force = False

            # --- noticing sleep / big clock jumps
            wall = time.time()
            if abs(wall - last_wall) > MAX_SLEEP * 3:
                log.info("clock jump or wake-up detected - re-applying")
                force = True
            last_wall = wall

            # --- login settle retries
            mono = time.monotonic()
            while retry_marks and retry_marks[0] <= mono:
                retry_marks.pop(0)
                force = True

            # --- latest settings (keep old copy if the file is briefly unreadable)
            try:
                cfg = store.load()
            except StoreError as exc:
                log.warning("%s", exc)

            entry = schedule.usable_entry(cfg.entries, schedule.minute_of_day(now))
            delay = MAX_SLEEP

            if entry is not None:
                try:
                    mtime = os.path.getmtime(entry.path)
                except OSError:
                    mtime = 0.0
                key = (entry.id, mtime)
                if force or key != last_key:
                    try:
                        wallpaper.set_wallpaper(entry.path)
                        last_key = key
                        last_error = ""
                        log.info("wallpaper -> %s (%s)", entry.name, entry.path)
                    except WallpaperError as exc:
                        last_key = None
                        delay = 2.0 if (time.monotonic() - started) < 90 else 10.0
                        if str(exc) != last_error:
                            log.error("could not set wallpaper: %s", exc)
                            last_error = str(exc)
            else:
                last_key = None

            # --- sleep until the next change (but wake often enough to stay accurate)
            nxt = schedule.next_change(cfg.entries, datetime.now())
            if nxt is not None:
                until = (nxt[1] - datetime.now()).total_seconds()
                delay = min(delay, max(0.2, until + 0.3))
            if retry_marks:
                delay = min(delay, max(0.2, retry_marks[0] - time.monotonic()))
            stop.wait(delay)
    except Exception:  # pragma: no cover - last line of defence
        log.exception("scheduler crashed")
        return 1
    finally:
        lock.release()
        log.info("scheduler stopped")
    return 0
