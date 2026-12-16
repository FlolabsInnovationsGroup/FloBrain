"""
Tests for GET /api/time/report/me/.

Every expected number below is computed by hand from the fixture in
PersonalReportFixtureTests.setUp. The report week used throughout is
Monday 2026-11-23 to Sunday 2026-11-29, requested with ?week_of=2026-11-25.

An entry belongs to the week and day in which it STARTED, in REPORT_TIMEZONE.
Running timers (no duration yet) are not counted.
"""
from django.test import override_settings

from .support import TimeTrackingTestCase, utc

URL = "/api/time/report/me/"
WEEK = {"week_of": "2026-11-25"}


def rows(items, *keys):
    return [tuple(item[key] for key in keys) for item in items]


@override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=0)
class PersonalReportFixtureTests(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        ana = self.ana

        # ---- inside the week (Mon 23 Nov to Sun 29 Nov) ----
        # Mon 23: p1 1.5h (5400 s) and t1 1h (3600 s)
        self.make_entry(ana, self.p1, utc(2026, 11, 23, 9, 0), 5400)
        self.make_entry(ana, self.t1, utc(2026, 11, 23, 14, 0), 3600)
        # Tue 24: t1 2.25h (8100 s)
        self.make_entry(ana, self.t1, utc(2026, 11, 24, 9, 0), 8100)
        # Wed 25: t2 0.75h (2700 s)
        self.make_entry(ana, self.t2, utc(2026, 11, 25, 13, 0), 2700)
        # Sun 29 23:30 to Mon 30 00:30: 1h (3600 s). It started on Sunday, so
        # all of it is counted on Sunday even though it ends next week.
        self.make_entry(ana, self.t2, utc(2026, 11, 29, 23, 30), 3600)

        # ---- must NOT be counted ----
        # previous week (Sun 22 Nov 22:00 UTC)
        self.make_entry(ana, self.t1, utc(2026, 11, 22, 22, 0), 3600)
        # next week (Mon 30 Nov 09:00)
        self.make_entry(ana, self.p1, utc(2026, 11, 30, 9, 0), 3600)
        # someone else's time on the same task, same week
        self.make_entry(self.ben, self.t1, utc(2026, 11, 24, 9, 0), 7200)
        # a timer that is still running has no duration yet
        self.make_entry(ana, self.t1, utc(2026, 11, 26, 9, 0))

    def get(self, params=WEEK):
        self.auth(self.ana)
        response = self.client.get(URL, params)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_requires_authentication(self):
        self.assertEqual(self.client.get(URL).status_code, 401)

    def test_week_window(self):
        body = self.get()
        self.assertEqual(
            body["week"],
            {
                "start_date": "2026-11-23",
                "end_date": "2026-11-29",
                "timezone": "UTC",
                "week_start_day": "monday",
            },
        )

    def test_total_hours(self):
        # 5400 + 3600 + 8100 + 2700 + 3600 = 23400 s = 6.5 h
        body = self.get()
        self.assertEqual(body["total_seconds"], 23400)
        self.assertEqual(body["total_hours"], 6.5)

    def test_breakdown_by_task(self):
        # t1: 3600 + 8100 = 11700 s = 3.25 h
        # t2: 2700 + 3600 =  6300 s = 1.75 h
        # p1:                5400 s = 1.5 h
        body = self.get()
        self.assertEqual(
            rows(body["by_task"], "task_id", "seconds", "hours"),
            [
                (self.t1.id, 11700, 3.25),
                (self.t2.id, 6300, 1.75),
                (self.p1.id, 5400, 1.5),
            ],
        )
        first = body["by_task"][0]
        self.assertEqual(first["title"], "Build API")
        self.assertEqual(first["board_id"], self.alpha_board.id)
        self.assertEqual(first["board_name"], "Alpha Board")

    def test_breakdown_by_board(self):
        # Alpha board: 11700 + 6300 = 18000 s = 5.0 h
        # Personal board:             5400 s = 1.5 h
        body = self.get()
        self.assertEqual(
            rows(body["by_board"], "board_id", "board_name", "seconds", "hours"),
            [
                (self.alpha_board.id, "Alpha Board", 18000, 5.0),
                (self.ana_board.id, "Personal Board", 5400, 1.5),
            ],
        )

    def test_daily_distribution_has_seven_days_including_empty_ones(self):
        # Mon 5400 + 3600 = 9000 s = 2.5 h
        # Tue 8100 s = 2.25 h
        # Wed 2700 s = 0.75 h
        # Thu, Fri, Sat: 0
        # Sun 3600 s = 1.0 h
        body = self.get()
        self.assertEqual(
            rows(body["daily"], "date", "seconds", "hours"),
            [
                ("2026-11-23", 9000, 2.5),
                ("2026-11-24", 8100, 2.25),
                ("2026-11-25", 2700, 0.75),
                ("2026-11-26", 0, 0.0),
                ("2026-11-27", 0, 0.0),
                ("2026-11-28", 0, 0.0),
                ("2026-11-29", 3600, 1.0),
            ],
        )

    def test_the_three_views_of_the_data_agree(self):
        body = self.get()
        for key in ("by_task", "by_board", "daily"):
            with self.subTest(key=key):
                self.assertEqual(
                    sum(item["seconds"] for item in body[key]),
                    body["total_seconds"],
                )

    def test_does_not_leak_other_users_hours(self):
        self.auth(self.ben)
        body = self.client.get(URL, WEEK).json()
        # ben only has the single 2h entry on t1.
        self.assertEqual(body["total_seconds"], 7200)
        self.assertEqual(body["total_hours"], 2.0)

    def test_week_without_entries_returns_zeros(self):
        body = self.get({"week_of": "2026-01-07"})
        self.assertEqual(body["total_seconds"], 0)
        self.assertEqual(body["total_hours"], 0.0)
        self.assertEqual(body["by_task"], [])
        self.assertEqual(body["by_board"], [])
        self.assertEqual(len(body["daily"]), 7)
        self.assertTrue(all(day["seconds"] == 0 for day in body["daily"]))

    def test_defaults_to_the_current_week(self):
        from unittest import mock

        with mock.patch(
            "django.utils.timezone.now", return_value=utc(2026, 11, 27, 12)
        ):
            body = self.get(params={})
        self.assertEqual(body["week"]["start_date"], "2026-11-23")
        self.assertEqual(body["total_seconds"], 23400)

    def test_invalid_week_of_is_400(self):
        self.auth(self.ana)
        for value in ("last-week", "2026-13-01", "23/11/2026"):
            with self.subTest(value=value):
                response = self.client.get(URL, {"week_of": value})
                self.assertEqual(response.status_code, 400)

    def test_a_user_who_lost_access_to_a_task_still_sees_their_own_hours(self):
        from teams.models import TeamMember

        TeamMember.objects.filter(team=self.alpha, user=self.ana).delete()
        body = self.get()
        self.assertEqual(body["total_seconds"], 23400)


class PersonalReportWeekBoundaryTests(TimeTrackingTestCase):
    """The same two entries land in different weeks depending on settings."""

    def setUp(self):
        super().setUp()
        # Sun 22 Nov 23:30 UTC = Mon 23 Nov 00:30 in Lagos (UTC+1). 1800 s.
        self.make_entry(self.ana, self.t1, utc(2026, 11, 22, 23, 30), 1800)
        # Sun 29 Nov 23:30 UTC = Mon 30 Nov 00:30 in Lagos. 3600 s.
        self.make_entry(self.ana, self.t1, utc(2026, 11, 29, 23, 30), 3600)

    def get(self):
        self.auth(self.ana)
        response = self.client.get(URL, WEEK)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    @override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=0)
    def test_utc_monday_week(self):
        # Only the Sunday 29 Nov entry falls in Mon 23 to Sun 29 (UTC).
        body = self.get()
        self.assertEqual(body["total_seconds"], 3600)
        self.assertEqual(body["daily"][-1]["date"], "2026-11-29")
        self.assertEqual(body["daily"][-1]["seconds"], 3600)

    @override_settings(REPORT_TIMEZONE="Africa/Lagos", WEEK_START_DAY=0)
    def test_lagos_monday_week_moves_both_entries(self):
        # In Lagos the first entry is Monday 23 (in), the second is Monday 30
        # (next week, out).
        body = self.get()
        self.assertEqual(body["week"]["timezone"], "Africa/Lagos")
        self.assertEqual(body["total_seconds"], 1800)
        self.assertEqual(body["daily"][0]["date"], "2026-11-23")
        self.assertEqual(body["daily"][0]["seconds"], 1800)

    @override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=0)
    def test_entry_exactly_on_a_boundary_belongs_to_the_week_it_opens(self):
        # Mon 23 Nov 00:00:00 starts this week (in). Mon 30 Nov 00:00:00
        # starts the next one (out). ben has no other entries.
        self.make_entry(self.ben, self.t1, utc(2026, 11, 23, 0, 0, 0), 600)
        self.make_entry(self.ben, self.t1, utc(2026, 11, 30, 0, 0, 0), 900)
        self.auth(self.ben)
        body = self.client.get(URL, WEEK).json()
        self.assertEqual(body["total_seconds"], 600)
        self.assertEqual(body["daily"][0]["seconds"], 600)

    @override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=6)
    def test_sunday_week_start(self):
        # Week is Sun 22 Nov to Sat 28 Nov. Only the first entry is in.
        body = self.get()
        self.assertEqual(body["week"]["start_date"], "2026-11-22")
        self.assertEqual(body["week"]["end_date"], "2026-11-28")
        self.assertEqual(body["week"]["week_start_day"], "sunday")
        self.assertEqual(body["total_seconds"], 1800)
        self.assertEqual(body["daily"][0]["date"], "2026-11-22")
