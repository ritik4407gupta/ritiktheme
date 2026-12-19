"""Start / stop the background scheduler from the command line app."""

from __future__ import annotations

import os
import signal
import subprocess
import time
from typing import Optional

from . import autostart, lock, paths
from .errors import UserError


def is_running() -> Optional[int]:
    return lock.running_pid()


def start() -> int:
    """Launch the scheduler in the background. Returns its PID (existing one if already running)."""
    existing = lock.running_pid()
    if existing:
        return existing

    kwargs = {}
    if paths.is_windows():
        flags = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED | NEW_PROCESS_GROUP | NO_WINDOW
        kwargs["creationflags"] = flags
    else:
        kwargs["start_new_session"] = True

    try:
        subprocess.Popen(
            autostart.run_command(login=False),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            env=autostart.background_env(),
            **kwargs,
        )
    except OSError as exc:
        raise UserError(
            "I couldn't start the background scheduler.",
            hint=f"Your system said: {exc.strerror or exc}",
        )

    deadline = time.time() + 6
    while time.time() < deadline:
        pid = lock.running_pid()
        if pid:
            return pid
        time.sleep(0.05)
    raise UserError(
        "The scheduler didn't wake up in time.",
        hint=f"Have a look at the log for clues: {paths.log_file()}",
    )


def stop() -> bool:
    """Stop the background scheduler. True if one was running."""
    pid = lock.running_pid()
    if not pid:
        try:
            paths.pid_file().unlink()
        except OSError:
            pass
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    deadline = time.time() + 5
    while time.time() < deadline and lock.pid_alive(pid):
        time.sleep(0.05)
    if lock.pid_alive(pid):
        try:
            os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
        except OSError:
            pass
    try:
        paths.pid_file().unlink()
    except OSError:
        pass
    return True
