"""Friendly exceptions. A UserError is always safe to show to the user as-is."""

from __future__ import annotations

from typing import Optional


class UserError(Exception):
    """Something the user can fix. Carries a friendly message and an optional hint."""

    def __init__(self, message: str, hint: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.hint = hint


class WallpaperError(Exception):
    """The operating system refused (or could not) change the wallpaper."""


class StoreError(Exception):
    """The settings file could not be read or written right now."""
