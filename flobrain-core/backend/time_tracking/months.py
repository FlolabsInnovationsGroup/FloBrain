"""
Report months. Same rules as periods.py: midnight boundaries on calendar
dates, localised in settings.REPORT_TIMEZONE.
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta, tzinfo

from django.utils import timezone

from .periods import (
    get_report_timezone,
    get_week_start_day,
    start_of_day,
    week_window_for,
)

MONTH_RE = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
MAX_MONTHS_BACK = 24


class InvalidMonth(ValueError):
    pass


def _index(year, month):
    return year * 12 + month - 1


def parse_month(value, today=None):
    """Return (year, month) for a strict YYYY-MM string, else raise InvalidMonth."""
    if not isinstance(value, str) or not MONTH_RE.fullmatch(value):
        raise InvalidMonth("month must use the format YYYY-MM.")
    year, month = int(value[:4]), int(value[5:])
    if year < 1:
        raise InvalidMonth("month must use the format YYYY-MM.")
    if today is None:
        today = timezone.now().astimezone(get_report_timezone()).date()
    back = _index(today.year, today.month) - _index(year, month)
    if back < 0:
        raise InvalidMonth("month cannot be in the future.")
    if back > MAX_MONTHS_BACK:
        raise InvalidMonth(
            f"month cannot be more than {MAX_MONTHS_BACK} months back."
        )
    return year, month


@dataclass(frozen=True)
class MonthWindow:
    year: int
    month: int
    start_date: date
    end_date: date  # inclusive
    start: object  # aware datetime
    end: object  # aware datetime, exclusive
    tz: tzinfo
    week_start_day: int

    def days(self):
        n = (self.end_date - self.start_date).days + 1
        return [self.start_date + timedelta(days=i) for i in range(n)]

    def weeks(self):
        """Report weeks overlapping the month, clipped to the month."""
        out = []
        w = week_window_for(self.start_date, self.tz, self.week_start_day)
        while w.start_date <= self.end_date:
            first = max(w.start_date, self.start_date)
            last = min(w.end_date, self.end_date)
            out.append({
                "start_date": first,
                "end_date": last,
                "start": start_of_day(first, self.tz),
                "end": start_of_day(last + timedelta(days=1), self.tz),
            })
            w = week_window_for(
                w.end_date + timedelta(days=1), self.tz, self.week_start_day
            )
        return out

    def as_dict(self):
        return {
            "month": f"{self.year:04d}-{self.month:02d}",
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "timezone": getattr(self.tz, "key", str(self.tz)),
        }


def month_window(year, month):
    tz = get_report_timezone()
    first = date(year, month, 1)
    nxt = date(year + month // 12, month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return MonthWindow(
        year=year, month=month, start_date=first, end_date=last,
        start=start_of_day(first, tz), end=start_of_day(nxt, tz),
        tz=tz, week_start_day=get_week_start_day(),
    )