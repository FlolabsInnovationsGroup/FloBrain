from unittest import mock

from django.test import override_settings

from .support import TimeTrackingTestCase, utc


def url(team_id):
    return f"/api/time/report/team/{team_id}/"


MONTH = {"month": "2026-11"}


@override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=0)
class TeamMonthReportTests(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch(
            "django.utils.timezone.now",
            return_value=utc(2026, 12, 9, 12),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        e = self.make_entry
        e(self.ana, self.t1, utc(2026, 11, 23, 9), 10800, self.proj_x)
        e(self.ana, self.t2, utc(2026, 11, 24, 9), 5400, self.proj_y)
        e(self.ben, self.t1, utc(2026, 11, 25, 9), 7200, self.proj_x)
        e(self.lead, self.t2, utc(2026, 11, 26, 9), 1800)
        e(self.ana, self.t1, utc(2026, 11, 17, 9), 7200, self.proj_x)
        e(self.ben, self.t2, utc(2026, 11, 18, 9), 10800, self.proj_y)
        e(self.lead, self.t1, utc(2026, 11, 19, 9), 3600, self.proj_x)
        e(self.ana, self.t1, utc(2026, 11, 30, 9), 3600)

        # Entries outside the Alpha team report.
        e(self.ben, self.beta_task, utc(2026, 11, 25, 9), 18000, self.proj_z)
        e(self.ana, self.p1, utc(2026, 11, 25, 9), 14400)
        e(self.ben, self.t1, utc(2026, 11, 27, 9))

    def get(self, user=None, params=MONTH):
        self.auth(user or self.lead)
        response = self.client.get(url(self.alpha.id), params)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_access(self):
        for user, expected in [
            (self.lead, 200),
            (self.ana, 403),
            (self.ivy, 403),
            (self.outsider, 403),
        ]:
            with self.subTest(user=user):
                self.auth(user)
                response = self.client.get(url(self.alpha.id), MONTH)
                self.assertEqual(response.status_code, expected)

    def test_non_lead_gets_403_even_for_a_bad_month(self):
        self.auth(self.ivy)
        response = self.client.get(
            url(self.alpha.id),
            {"month": "2026-13"},
        )
        self.assertEqual(response.status_code, 403)

    def test_unknown_team_is_404(self):
        self.auth(self.lead)
        response = self.client.get(url(999999), MONTH)
        self.assertEqual(response.status_code, 404)

    def test_bad_month_is_400_for_a_lead(self):
        self.auth(self.lead)
        response = self.client.get(
            url(self.alpha.id),
            {"month": "2027-01"},
        )
        self.assertEqual(response.status_code, 400)

    def test_totals(self):
        body = self.get()
        self.assertEqual(
            body["team"],
            {"id": self.alpha.id, "name": "Alpha"},
        )
        self.assertEqual(body["total_seconds"], 50400)
        self.assertEqual(body["total_hours"], 14.0)
        self.assertEqual(body["entry_count"], 8)

    def test_members_include_zero_hour_members(self):
        body = self.get()
        self.assertEqual(
            [
                (m["name"], m["seconds"], m["entry_count"])
                for m in body["by_member"]
            ],
            [
                ("ana", 27000, 4),
                ("ben", 18000, 2),
                ("lead", 5400, 2),
                ("ivy", 0, 0),
            ],
        )

    def test_projects(self):
        body = self.get()
        self.assertEqual(
            [(p["name"], p["seconds"]) for p in body["by_project"]],
            [
                ("Project X", 28800),
                ("Project Y", 16200),
                ("Unassigned", 5400),
            ],
        )

    def test_weekly(self):
        body = self.get()
        self.assertEqual(
            [w["seconds"] for w in body["weekly"]],
            [0, 0, 0, 21600, 25200, 3600],
        )

    def test_breakdowns_add_up(self):
        body = self.get()
        for key in ("by_member", "by_project", "daily", "weekly"):
            with self.subTest(key=key):
                self.assertEqual(
                    sum(row["seconds"] for row in body[key]),
                    body["total_seconds"],
                )

    def test_no_month_keeps_the_weekly_shape(self):
        body = self.get(params={"week_of": "2026-11-25"})
        self.assertIn("week_over_week", body)
        self.assertNotIn("month", body)