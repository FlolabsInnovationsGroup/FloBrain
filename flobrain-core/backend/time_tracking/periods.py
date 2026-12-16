"""
Report weeks and months.

A week starts on settings.WEEK_START_DAY (0 = Monday ... 6 = Sunday) at
midnight in settings.REPORT_TIMEZONE.

Boundaries are computed on calendar dates and then localised, so weeks
containing daylight-saving changes can be 167 or 169 hours long.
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


def start_of_day(day, tz):
    return datetime.combine(day, time.min, tzinfo=tz)


@dataclass(frozen=True)
class WeekWindow:
    start_date: date
    end_date: date
    start: datetime
    end: datetime
    tz: tzinfo
    week_start_day: int

    def previous(self):
        return week_window_for(
            self.start_date - timedelta(days=7),
            self.tz,
            self.week_start_day,
        )

    def days(self):
        return [
            self.start_date + timedelta(days=i)
            for i in range(7)
        ]

    def as_dict(self):
        return {
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "timezone": getattr(self.tz, "key", str(self.tz)),
            "week_start_day": WEEKDAY_NAMES[self.week_start_day],
        }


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


@dataclass(frozen=True)
class MonthWindow:
    start_date: date
    end_date: date
    start: datetime
    end: datetime
    tz: tzinfo

    def days(self):
        """Return every calendar date in this month."""
        return [
            self.start_date + timedelta(days=i)
            for i in range((self.end_date - self.start_date).days + 1)
        ]

    def weeks(self):
        """
        Return calendar weeks overlapping this month.

        The first and last weeks are clipped to the month boundaries.
        """
        week_start_day = get_week_start_day()
        weeks = []
        current_day = self.start_date

        while current_day <= self.end_date:
            full_week = week_window_for(
                current_day,
                self.tz,
                week_start_day,
            )

            clipped_start = max(full_week.start_date, self.start_date)
            clipped_end = min(full_week.end_date, self.end_date)

            weeks.append(
                WeekWindow(
                    start_date=clipped_start,
                    end_date=clipped_end,
                    start=start_of_day(clipped_start, self.tz),
                    end=start_of_day(
                        clipped_end + timedelta(days=1),
                        self.tz,
                    ),
                    tz=self.tz,
                    week_start_day=week_start_day,
                )
            )

            current_day = clipped_end + timedelta(days=1)

        return weeks

    def as_dict(self):
        return {
            "month": self.start_date.strftime("%Y-%m"),
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "timezone": getattr(self.tz, "key", str(self.tz)),
        }


def month_window_for(day, tz):
    """Return the calendar month containing `day` in the given timezone."""
    start_date = date(day.year, day.month, 1)

    if day.month == 12:
        next_month = date(day.year + 1, 1, 1)
    else:
        next_month = date(day.year, day.month + 1, 1)

    end_date = next_month - timedelta(days=1)

    return MonthWindow(
        start_date=start_date,
        end_date=end_date,
        start=start_of_day(start_date, tz),
        end=start_of_day(next_month, tz),
        tz=tz,
    )


def report_month(day=None):
    """The month containing `day`, or the current month when day is None."""
    tz = get_report_timezone()
    if day is None:
        day = timezone.now().astimezone(tz).date()

    return month_window_for(day, tz)