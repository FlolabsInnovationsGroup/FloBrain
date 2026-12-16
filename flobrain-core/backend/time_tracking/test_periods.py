"""Unit tests for the report-week helpers (WEEK_START_DAY, REPORT_TIMEZONE)."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from .periods import (
    get_report_timezone,
    get_week_start_day,
    week_window_for,
)
from .support import UTC, utc


class WeekWindowTests(SimpleTestCase):
    # 2026-11-23 is a Monday, 2026-11-29 a Sunday.

    def test_monday_start_from_midweek(self):
        window = week_window_for(date(2026, 11, 25), UTC, 0)
        self.assertEqual(window.start_date, date(2026, 11, 23))
        self.assertEqual(window.end_date, date(2026, 11, 29))
        self.assertEqual(window.start, utc(2026, 11, 23))
        self.assertEqual(window.end, utc(2026, 11, 30))

    def test_monday_start_on_monday_and_on_sunday(self):
        on_monday = week_window_for(date(2026, 11, 23), UTC, 0)
        on_sunday = week_window_for(date(2026, 11, 29), UTC, 0)
        self.assertEqual(on_monday.start_date, date(2026, 11, 23))
        self.assertEqual(on_sunday.start_date, date(2026, 11, 23))

    def test_sunday_start(self):
        window = week_window_for(date(2026, 11, 25), UTC, 6)
        self.assertEqual(window.start_date, date(2026, 11, 22))
        self.assertEqual(window.end_date, date(2026, 11, 28))

    def test_window_is_midnight_in_report_timezone(self):
        # Lagos is UTC+1 with no DST: Monday 00:00 there is Sunday 23:00 UTC.
        window = week_window_for(
            date(2026, 11, 25), ZoneInfo("Africa/Lagos"), 0
        )
        self.assertEqual(window.start, utc(2026, 11, 22, 23))
        self.assertEqual(window.end, utc(2026, 11, 29, 23))

    def test_window_spanning_dst_change_is_167_hours(self):
        # US clocks spring forward on Sunday 2026-03-08, so this
        # Monday-to-Sunday week has one hour fewer than 168.
        window = week_window_for(
            date(2026, 3, 4), ZoneInfo("America/New_York"), 0
        )
        self.assertEqual(window.start_date, date(2026, 3, 2))
        elapsed = window.end.astimezone(UTC) - window.start.astimezone(UTC)
        self.assertEqual(elapsed, timedelta(hours=167))

    def test_previous_window(self):
        window = week_window_for(date(2026, 11, 25), UTC, 0)
        previous = window.previous()
        self.assertEqual(previous.start_date, date(2026, 11, 16))
        self.assertEqual(previous.end_date, date(2026, 11, 22))
        self.assertEqual(previous.end, window.start)


class ReportSettingsTests(SimpleTestCase):
    @override_settings(REPORT_TIMEZONE="Africa/Lagos")
    def test_timezone_is_read_from_settings(self):
        self.assertEqual(get_report_timezone(), ZoneInfo("Africa/Lagos"))

    @override_settings(REPORT_TIMEZONE="Mars/Olympus_Mons")
    def test_unknown_timezone_is_a_configuration_error(self):
        with self.assertRaises(ImproperlyConfigured):
            get_report_timezone()

    @override_settings(WEEK_START_DAY=6)
    def test_week_start_day_is_read_from_settings(self):
        self.assertEqual(get_week_start_day(), 6)

    @override_settings(WEEK_START_DAY=7)
    def test_week_start_day_out_of_range_is_a_configuration_error(self):
        with self.assertRaises(ImproperlyConfigured):
            get_week_start_day()
