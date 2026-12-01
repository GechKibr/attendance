"""Local session-state computation based on the system clock.

The kiosk cannot call the backend's current-session endpoint (it requires user
auth, not device auth), so it derives the current session from wall-clock time
using the same defaults as the backend seed data:

    Morning   08:30 – 12:00  (Ethiopian clock: 02:30 – 06:00)
    Afternoon 13:30 – 17:30  (Ethiopian clock: 07:30 – 11:30)

A ±60-minute acceptance window is applied around each boundary so that
employees arriving early or leaving a little late are still matched to the
right session.

Ethiopian clock note: Ethiopian time = standard time − 6 hours, so
  standard 08:30 = Ethiopian 02:30
  standard 13:30 = Ethiopian 07:30
"""

from dataclasses import dataclass
from datetime import datetime, time


# Session windows (standard 24-h local time).
_MORNING_START = time(8, 30)
_MORNING_END = time(12, 0)
_AFTERNOON_START = time(13, 30)
_AFTERNOON_END = time(17, 30)

# Acceptance margin in minutes around each boundary.
_MARGIN_MINUTES = 60


def _time_to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


@dataclass
class SessionState:
    """Current local session information."""

    session_type: str   # "morning" | "afternoon" | "none"
    start: str          # "HH:MM" of session window start
    end: str            # "HH:MM" of session window end
    is_active: bool     # True when now falls within the acceptance window
    label: str          # Human-readable, e.g. "Morning session (08:30 – 12:00)"


def current_session_state(now: datetime | None = None) -> SessionState:
    """Return the session state for *now* (defaults to the local wall clock)."""
    if now is None:
        now = datetime.now().astimezone()

    current = now.hour * 60 + now.minute

    morning_open = _time_to_minutes(_MORNING_START) - _MARGIN_MINUTES
    morning_close = _time_to_minutes(_MORNING_END) + _MARGIN_MINUTES
    afternoon_open = _time_to_minutes(_AFTERNOON_START) - _MARGIN_MINUTES
    afternoon_close = _time_to_minutes(_AFTERNOON_END) + _MARGIN_MINUTES

    if morning_open <= current <= morning_close:
        is_active = _time_to_minutes(_MORNING_START) <= current <= _time_to_minutes(_MORNING_END)
        return SessionState(
            session_type="morning",
            start=_MORNING_START.strftime("%H:%M"),
            end=_MORNING_END.strftime("%H:%M"),
            is_active=is_active,
            label=f"Morning session ({_MORNING_START.strftime('%H:%M')} – {_MORNING_END.strftime('%H:%M')})",
        )

    if afternoon_open <= current <= afternoon_close:
        is_active = (
            _time_to_minutes(_AFTERNOON_START) <= current <= _time_to_minutes(_AFTERNOON_END)
        )
        return SessionState(
            session_type="afternoon",
            start=_AFTERNOON_START.strftime("%H:%M"),
            end=_AFTERNOON_END.strftime("%H:%M"),
            is_active=is_active,
            label=f"Afternoon session ({_AFTERNOON_START.strftime('%H:%M')} – {_AFTERNOON_END.strftime('%H:%M')})",
        )

    return SessionState(
        session_type="none",
        start="",
        end="",
        is_active=False,
        label="No active session",
    )
