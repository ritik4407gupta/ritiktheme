"""Checks a user-typed wallpaper location and turns every problem into a sweet message."""

from __future__ import annotations

import os
from pathlib import Path

from . import paths
from .errors import UserError


def supported_exts():
    if paths.is_windows():
        return (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff")
    if paths.is_mac():
        return (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".heic", ".webp")
    return (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")


def clean_user_path(text: str) -> str:
    """Handle quotes from drag-and-drop, file:// links, ~ and %ENV% / $ENV variables."""
    s = (text or "").strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1].strip()
    if s.lower().startswith("file://"):
        from urllib.parse import unquote, urlparse

        parsed = urlparse(s)
        s = unquote(parsed.path)
        if paths.is_windows() and len(s) > 2 and s[0] == "/" and s[2] == ":":
            s = s[1:]
    # Terminals escape spaces when you drag a file in (my\ photo.png)
    if not paths.is_windows() and "\\ " in s:
        s = s.replace("\\ ", " ")
    s = os.path.expandvars(os.path.expanduser(s))
    return s


def _looks_like_image(p: Path, ext: str) -> bool:
    try:
        with open(str(p), "rb") as fh:
            head = fh.read(16)
    except OSError:
        return False
    if ext == ".png":
        return head.startswith(b"\x89PNG")
    if ext in (".jpg", ".jpeg"):
        return head[:2] == b"\xff\xd8"
    if ext == ".bmp":
        return head[:2] == b"BM"
    if ext == ".gif":
        return head[:4] == b"GIF8"
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    return True


def resolve_image_path(text: str) -> Path:
    cleaned = clean_user_path(text)
    if not cleaned:
        raise UserError(
            "You didn't type a location yet.",
            hint="Paste the path of a picture, or type 'browse' to pick one.",
        )
    p = Path(cleaned)
    try:
        exists = p.exists()
    except OSError:
        exists = False
    if not exists:
        raise UserError(
            "I looked everywhere, but I couldn't find a wallpaper at:\n"
            f"{cleaned}",
            hint="Please check the spelling, or add some other wallpaper. "
                 "Tip: type 'browse' and pick one from your folders.",
        )
    if p.is_dir():
        raise UserError(
            "That location is a folder, not a picture.",
            hint="Type 'browse' to open it and choose an image inside.",
        )
    ext = p.suffix.lower()
    if ext not in supported_exts():
        nice = ", ".join(e.lstrip(".").upper() for e in supported_exts())
        raise UserError(
            f"I can't use \"{p.name}\" as a wallpaper on this computer.",
            hint=f"Please add another wallpaper. Supported types: {nice}.",
        )
    if not os.access(str(p), os.R_OK):
        raise UserError(
            f"I'm not allowed to open \"{p.name}\".",
            hint="Please add some other wallpaper, or fix the file's permissions.",
        )
    try:
        size = p.stat().st_size
    except OSError:
        size = 0
    if size == 0 or not _looks_like_image(p, ext):
        raise UserError(
            f"\"{p.name}\" doesn't look like a valid picture (it may be empty or damaged).",
            hint="Please add some other wallpaper.",
        )
    return p.resolve()
