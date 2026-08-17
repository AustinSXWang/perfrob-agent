from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


def duration_ms(start_us: float, end_us: float) -> float:
    return max(0.0, (float(end_us) - float(start_us)) / 1000.0)


def parse_timestamp(value: str | float | int | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (float, int)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    text = str(value).strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        for fmt in ("%m-%d %H:%M:%S.%f", "%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
                # Android logcat omits the year; align it to the current UTC
                # year so a trace-aligned window can be applied sensibly.
                if "%Y" not in fmt:
                    parsed = parsed.replace(year=datetime.now(timezone.utc).year)
                return parsed
            except ValueError:
                continue
    return None


def expand_window(start: datetime, end: datetime, before_minutes: float, after_minutes: float) -> tuple[datetime, datetime]:
    return start - timedelta(minutes=before_minutes), end + timedelta(minutes=after_minutes)


def nearest(rows: list[dict[str, Any]], key: str, value: float) -> dict[str, Any] | None:
    candidates = [row for row in rows if row.get(key) is not None]
    return min(candidates, key=lambda row: abs(float(row[key]) - value), default=None)
