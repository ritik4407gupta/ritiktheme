"""Single-instance guard for the background scheduler (a PID file that can't go stale)."""

from __future__ import annotations

import os
import subprocess
from typing import Optional

from . import paths


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if paths.is_windows():
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _is_ours(pid: int) -> bool:
    """Guard against PID re-use: the process must really be RitikTheme."""
    if paths.is_windows():
        return True
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            return b"ritiktheme" in fh.read().lower()
    except OSError:
        pass
    try:
        out = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).stdout.decode("utf-8", "replace")
        return "ritiktheme" in out.lower() if out.strip() else False
    except (OSError, subprocess.SubprocessError):
        return True


def read_pid() -> Optional[int]:
    try:
        text = paths.pid_file().read_text(encoding="utf-8").strip()
        return int(text)
    except (OSError, ValueError):
        return None


def running_pid() -> Optional[int]:
    """PID of the live scheduler, or None."""
    pid = read_pid()
    if pid and pid != os.getpid() and pid_alive(pid) and _is_ours(pid):
        return pid
    return None


def acquire() -> bool:
    """Become the one-and-only scheduler. False if another one is already running."""
    pf = paths.pid_file()
    for _ in range(3):
        try:
            fd = os.open(str(pf), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if running_pid():
                return False
            try:  # stale file from a crash / reboot
                pf.unlink()
            except OSError:
                pass
            continue
        with os.fdopen(fd, "w") as fh:
            fh.write(str(os.getpid()))
        return True
    return False


def release() -> None:
    pf = paths.pid_file()
    try:
        if read_pid() == os.getpid():
            pf.unlink()
    except OSError:
        pass
