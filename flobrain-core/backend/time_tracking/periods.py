"""
Report weeks.

A week starts on settings.WEEK_START_DAY (0 = Monday ... 6 = Sunday) at
midnight in settings.REPORT_TIMEZONE, and lasts until the next such midnight.
Boundaries are computed on calendar dates and then localised, so a week that
contains a daylight-saving change is 167 or 169 hours long, not always 168.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

WEEKDAY_NAMES = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


def get_report_timezone():
    name = getattr(settings, "REPORT_TIMEZONE", "UTC")
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError) as exc:
        # ZoneInfoNotFoundError is a KeyError.
        raise ImproperlyConfigured(
            f"REPORT_TIMEZONE {name!r} is not a known IANA time zone."
        ) from exc


def get_week_start_day():
    value = getattr(settings, "WEEK_START_DAY", 0)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ImproperlyConfigured("WEEK_START_DAY must be an integer 0-6.")
    if not 0 <= value <= 6:
        raise ImproperlyConfigured(
            "WEEK_START_DAY must be between 0 (Monday) and 6 (Sunday)."
        )
    return value


@dataclass(frozen=True)
class WeekWindow:
    start_date: date  # first day of the week
    end_date: date  # last day of the week (inclusive)
    start: datetime  # aware, start_date at 00:00 in tz
    end: datetime  # aware, exclusive: the day after end_date at 00:00 in tz
    tz: tzinfo
    week_start_day: int

    def previous(self):
        return week_window_for(
            self.start_date - timedelta(days=7), self.tz, self.week_start_day
        )

    def days(self):
        return [self.start_date + timedelta(days=i) for i in range(7)]

    def as_dict(self):
        return {
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "timezone": getattr(self.tz, "key", str(self.tz)),
            "week_start_day": WEEKDAY_NAMES[self.week_start_day],
        }


def start_of_day(day, tz):
    return datetime.combine(day, time.min, tzinfo=tz)


def week_window_for(day, tz, week_start_day):
    offset = (day.weekday() - week_start_day) % 7
    start_date = day - timedelta(days=offset)
    end_date = start_date + timedelta(days=6)
    return WeekWindow(
        start_date=start_date,
        end_date=end_date,
        start=start_of_day(start_date, tz),
        end=start_of_day(end_date + timedelta(days=1), tz),
        tz=tz,
        week_start_day=week_start_day,
    )


def report_week(day=None):
    """The week containing `day`, or the current week when day is None."""
    tz = get_report_timezone()
    if day is None:
        day = timezone.now().astimezone(tz).date()
    return week_window_for(day, tz, get_week_start_day())
