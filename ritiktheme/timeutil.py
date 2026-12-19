"""12-hour clock helpers. Internally every time is 'minutes since midnight' (0..1439)."""

from __future__ import annotations

import re

from .errors import UserError

EXAMPLES = "6:30 AM, 7 PM, 12:00 AM, noon"

_PATTERNS = (
    re.compile(r"^(\d{1,2}):(\d{1,2})(am|pm|a|p)?$"),  # 6:30pm, 18:30
    re.compile(r"^(\d{1,2})(am|pm|a|p)$"),              # 7pm
    re.compile(r"^(\d{3,4})(am|pm|a|p)?$"),             # 630pm, 1830
)


def _bad(text: str, why: str) -> UserError:
    return UserError(
        f"Hmm, I couldn't understand the time \"{text}\". {why}",
        hint=f"Try something like: {EXAMPLES}",
    )


def parse_time(text: str) -> int:
    """Parse a user-typed time into minutes since midnight.

    Accepts: '6:30 AM', '6.30pm', '630 pm', '7 PM', '07:05 a.m.', 'noon', 'midnight',
    and 24-hour input such as '18:30'. A bare 1-12 hour with no AM/PM is rejected on
    purpose, because "6:30" could mean morning or evening.
    """
    raw = (text or "").strip()
    if not raw:
        raise _bad(raw, "It looks empty.")
    s = raw.lower().replace(".", "")
    s = re.sub(r"\s+", "", s)

    if s in ("noon", "midday"):
        return 12 * 60
    if s == "midnight":
        return 0

    hour = minute = None
    suffix = None
    m = _PATTERNS[0].match(s)
    if m:
        hour, minute, suffix = int(m.group(1)), int(m.group(2)), m.group(3)
        if len(m.group(2)) != 2:
            raise _bad(raw, "Minutes need two digits, like 6:05.")
    else:
        m = _PATTERNS[1].match(s)
        if m:
            hour, minute, suffix = int(m.group(1)), 0, m.group(2)
        else:
            m = _PATTERNS[2].match(s)
            if m:
                digits = m.group(1)
                suffix = m.group(2)
                if len(digits) == 3:
                    hour, minute = int(digits[0]), int(digits[1:])
                else:
                    hour, minute = int(digits[:2]), int(digits[2:])
    if hour is None:
        raise _bad(raw, "I didn't recognise that format.")

    if minute > 59:
        raise _bad(raw, "Minutes must be between 00 and 59.")

    if suffix:
        if not 1 <= hour <= 12:
            raise _bad(raw, "With AM/PM the hour must be between 1 and 12.")
        is_pm = suffix.startswith("p")
        hour = hour % 12 + (12 if is_pm else 0)
    else:
        if 1 <= hour <= 12:
            raise _bad(raw, "Please add AM or PM so I know which half of the day you mean.")
        if hour > 23:
            raise _bad(raw, "The hour must be between 1 and 12 (with AM/PM).")
        # hour == 0 or 13..23 -> clearly 24-hour input

    return hour * 60 + minute


def format_time(minutes: int) -> str:
    """Minutes since midnight -> '06:30 AM' (fixed width, so tables line up)."""
    minutes %= 24 * 60
    h, m = divmod(minutes, 60)
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12:02d}:{m:02d} {suffix}"


def format_duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h and m:
        return f"{h} hr {m} min"
    if h:
        return f"{h} hr"
    if m:
        return f"{m} min"
    return "less than a minute"
