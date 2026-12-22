from unittest import mock

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from .support import TimeTrackingTestCase, utc

URL = "/api/time/report/me/"
MONTH = {"month": "2026-11"}
NOW = utc(2026, 12, 9, 12)


@override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=0)
class PersonalMonthReportTests(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch("django.utils.timezone.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)

        ana = self.ana
        self.make_entry(ana, self.p1, utc(2026, 11, 1, 10), 1500)      # Sun 1
        self.make_entry(ana, self.t1, utc(2026, 11, 3, 9), 3600)       # Tue 3
        self.make_entry(ana, self.t2, utc(2026, 11, 3, 15), 1800)
        self.make_entry(ana, self.t1, utc(2026, 11, 24, 9), 7200, self.proj_x)
        self.make_entry(ana, self.t1, utc(2026, 11, 30, 23, 30), 1200)  # last day, 23:30
        # must NOT count
        self.make_entry(ana, self.t1, utc(2026, 10, 31, 23, 30), 900)   # previous month
        self.make_entry(ana, self.t1, utc(2026, 12, 1, 0, 0), 600)      # next month, on boundary
        self.make_entry(ana, self.t1, utc(2026, 11, 26, 9))             # running
        self.make_entry(self.ben, self.t1, utc(2026, 11, 3, 9), 5000)   # someone else

    def get(self, params=MONTH, user=None):
        self.auth(user or self.ana)
        response = self.client.get(URL, params)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_month_window(self):
        self.assertEqual(
            self.get()["month"],
            {"month": "2026-11", "start_date": "2026-11-01",
             "end_date": "2026-11-30", "timezone": "UTC"},
        )

    def test_total_and_entry_count(self):
        # 1500 + 3600 + 1800 + 7200 + 1200 = 15300 s = 4.25 h
        body = self.get()
        self.assertEqual(body["total_seconds"], 15300)
        self.assertEqual(body["total_hours"], 4.25)
        self.assertEqual(body["entry_count"], 5)

    def test_last_day_2330_counts_in_the_month_and_first_of_next_does_not(self):
        body = self.get()
        self.assertEqual(body["daily"][-1], {"date": "2026-11-30", "seconds": 1200, "hours": 0.33})
        december = self.get({"month": "2026-12"})
        self.assertEqual(december["total_seconds"], 600)

    def test_daily_has_every_day_of_the_month(self):
        body = self.get()
        self.assertEqual(len(body["daily"]), 30)
        by_date = {d["date"]: d["seconds"] for d in body["daily"]}
        self.assertEqual(by_date["2026-11-01"], 1500)
        self.assertEqual(by_date["2026-11-03"], 5400)
        self.assertEqual(by_date["2026-11-24"], 7200)
        self.assertEqual(by_date["2026-11-30"], 1200)
        self.assertEqual(by_date["2026-11-10"], 0)

    def test_weekly_split_is_clipped_to_the_month(self):
        body = self.get()
        self.assertEqual(
            [(w["start_date"], w["end_date"], w["seconds"]) for w in body["weekly"]],
            [
                ("2026-11-01", "2026-11-01", 1500),
                ("2026-11-02", "2026-11-08", 5400),
                ("2026-11-09", "2026-11-15", 0),
                ("2026-11-16", "2026-11-22", 0),
                ("2026-11-23", "2026-11-29", 7200),
                ("2026-11-30", "2026-11-30", 1200),
            ],
        )

    def test_by_task_only_task_entries(self):
        # t1 3600 + 7200 + 1200 = 12000, t2 1800, p1 1500
        body = self.get()
        self.assertEqual(
            [(r["task_id"], r["seconds"]) for r in body["by_task"]],
            [(self.t1.id, 12000), (self.t2.id, 1800), (self.p1.id, 1500)],
        )

    def test_by_project(self):
        body = self.get()
        self.assertEqual(
            [(r["project_id"], r["name"], r["seconds"]) for r in body["by_project"]],
            [(None, "Unassigned", 8100), (self.proj_x.id, "Project X", 7200)],
        )

    def test_breakdowns_add_up_to_the_total(self):
        body = self.get()
        for key in ("daily", "weekly", "by_project", "by_task"):
            with self.subTest(key=key):
                self.assertEqual(sum(r["seconds"] for r in body[key]), body["total_seconds"])

    def test_does_not_leak_other_users(self):
        self.assertEqual(self.get(user=self.ben)["total_seconds"], 5000)

    def test_empty_month(self):
        body = self.get({"month": "2026-01"})
        self.assertEqual(body["total_seconds"], 0)
        self.assertEqual(body["entry_count"], 0)
        self.assertEqual(body["by_task"], [])
        self.assertEqual(len(body["daily"]), 31)

    @override_settings(REPORT_TIMEZONE="Africa/Lagos")
    def test_month_boundaries_use_report_timezone(self):
        # 2026-10-31 23:30 UTC is 2026-11-01 00:30 in Lagos -> now inside November.
        body = self.get()
        self.assertEqual(body["total_seconds"], 15300 + 900 - 1200)
        # 2026-11-30 23:30 UTC is 2026-12-01 00:30 in Lagos -> moves out of November.
        self.assertEqual(body["daily"][-1]["seconds"], 0)

    def test_query_count_does_not_grow_with_entries(self):
        self.auth(self.ana)
        with CaptureQueriesContext(connection) as before:
            self.client.get(URL, MONTH)
        for i in range(25):
            self.make_entry(self.ana, self.t1, utc(2026, 11, 5 + i % 20, 8), 60)
        with CaptureQueriesContext(connection) as after:
            self.client.get(URL, MONTH)
        self.assertEqual(len(before), len(after))

    def test_validation_errors(self):
        self.auth(self.ana)
        cases = ["2026-13", "2026-00", "2026-1", "202611", "2027-01", "2024-11", "nope"]
        for value in cases:
            with self.subTest(month=value):
                response = self.client.get(URL, {"month": value})
                self.assertEqual(response.status_code, 400)
                self.assertIn("detail", response.json())

    def test_24_months_back_is_allowed(self):
        self.auth(self.ana)
        self.assertEqual(self.client.get(URL, {"month": "2024-12"}).status_code, 200)

    def test_month_and_week_of_together_is_400(self):
        self.auth(self.ana)
        response = self.client.get(URL, {"month": "2026-11", "week_of": "2026-11-25"})
        self.assertEqual(response.status_code, 400)

    def test_no_month_keeps_the_weekly_shape(self):
        body = self.get({"week_of": "2026-11-25"})
        self.assertEqual(
            set(body),
            {"week", "total_seconds", "total_hours", "by_task", "by_board", "daily"},
        )
        self.assertNotIn("month", body)

    def test_empty_month_param_falls_back_to_weekly(self):
        self.assertIn("week", self.get({"month": "", "week_of": ""}))

    def test_requires_authentication(self):
        self.assertEqual(self.client.get(URL, MONTH).status_code, 401)
