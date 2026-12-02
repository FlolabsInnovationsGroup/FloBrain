"""
Tests for GET /api/time/report/team/{id}/.

Fixture, all inside team Alpha's board unless noted. Current week is Monday
2026-11-23 to Sunday 2026-11-29; the previous week is 2026-11-16 to 2026-11-22.

Current week
    ana   t1  Project X   3h     (10800 s)   Mon 23
    ana   t2  Project Y   1.5h   ( 5400 s)   Tue 24
    ben   t1  Project X   2h     ( 7200 s)   Wed 25
    lead  t2  no project  0.5h   ( 1800 s)   Thu 26
    ivy   nothing

Previous week
    ana   t1  Project X   2h     ( 7200 s)   Tue 17
    ben   t2  Project Y   3h     (10800 s)   Wed 18
    lead  t1  Project X   1h     ( 3600 s)   Thu 19

Noise that must be ignored
    ben   Beta team task          5h  in the current week
    ana   personal-board task     4h  in the current week
    ana   t1                      1h  Mon 30 Nov (next week)
    ben   t1                      still running

Hand-computed results
    members, current   ana 16200 s (4.5h)  ben 7200 s (2h)  lead 1800 s (0.5h)  ivy 0
    total, current     25200 s (7.0h)
    members, previous  ana 7200 s (2h)  ben 10800 s (3h)  lead 3600 s (1h)  ivy 0
    total, previous    21600 s (6.0h)
    change             +3600 s (+1.0h), 3600 / 21600 = 16.67 %
    projects, current  X 18000 s (5h)  Y 5400 s (1.5h)  unassigned 1800 s (0.5h)
    projects, previous X 10800 s (3h)  Y 10800 s (3h)   unassigned 0
"""
from django.test import override_settings

from .support import TimeTrackingTestCase, utc


def url(team_id):
    return f"/api/time/report/team/{team_id}/"


WEEK = {"week_of": "2026-11-25"}


@override_settings(REPORT_TIMEZONE="UTC", WEEK_START_DAY=0)
class TeamReportFixtureTests(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        # current week
        self.make_entry(
            self.ana, self.t1, utc(2026, 11, 23, 9), 10800, self.proj_x
        )
        self.make_entry(
            self.ana, self.t2, utc(2026, 11, 24, 9), 5400, self.proj_y
        )
        self.make_entry(
            self.ben, self.t1, utc(2026, 11, 25, 9), 7200, self.proj_x
        )
        self.make_entry(self.lead, self.t2, utc(2026, 11, 26, 9), 1800)
        # previous week
        self.make_entry(
            self.ana, self.t1, utc(2026, 11, 17, 9), 7200, self.proj_x
        )
        self.make_entry(
            self.ben, self.t2, utc(2026, 11, 18, 9), 10800, self.proj_y
        )
        self.make_entry(
            self.lead, self.t1, utc(2026, 11, 19, 9), 3600, self.proj_x
        )
        # noise
        self.make_entry(
            self.ben, self.beta_task, utc(2026, 11, 25, 9), 18000, self.proj_z
        )
        self.make_entry(self.ana, self.p1, utc(2026, 11, 25, 9), 14400)
        self.make_entry(self.ana, self.t1, utc(2026, 11, 30, 9), 3600)
        self.make_entry(self.ben, self.t1, utc(2026, 11, 27, 9))

    def get(self, user=None, params=WEEK):
        self.auth(user or self.lead)
        response = self.client.get(url(self.alpha.id), params)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    # ---- access ----

    def test_requires_authentication(self):
        self.assertEqual(self.client.get(url(self.alpha.id)).status_code, 401)

    def test_team_lead_can_view(self):
        self.auth(self.lead)
        self.assertEqual(
            self.client.get(url(self.alpha.id), WEEK).status_code, 200
        )

    def test_regular_member_gets_403(self):
        self.auth(self.ana)
        self.assertEqual(
            self.client.get(url(self.alpha.id), WEEK).status_code, 403
        )

    def test_intern_gets_403(self):
        self.auth(self.ivy)
        self.assertEqual(
            self.client.get(url(self.alpha.id), WEEK).status_code, 403
        )

    def test_lead_of_another_team_gets_403(self):
        self.auth(self.outsider)
        self.assertEqual(
            self.client.get(url(self.alpha.id), WEEK).status_code, 403
        )

    def test_unknown_team_is_404(self):
        self.auth(self.lead)
        self.assertEqual(self.client.get(url(999999), WEEK).status_code, 404)

    # ---- numbers ----

    def test_team_and_weeks(self):
        body = self.get()
        self.assertEqual(
            body["team"], {"id": self.alpha.id, "name": "Alpha"}
        )
        self.assertEqual(body["week"]["start_date"], "2026-11-23")
        self.assertEqual(body["week"]["end_date"], "2026-11-29")
        self.assertEqual(body["previous_week"]["start_date"], "2026-11-16")
        self.assertEqual(body["previous_week"]["end_date"], "2026-11-22")

    def test_total_hours(self):
        body = self.get()
        self.assertEqual(body["total_seconds"], 25200)
        self.assertEqual(body["total_hours"], 7.0)

    def test_hours_per_member_including_members_with_no_time(self):
        body = self.get()
        by_name = {m["name"]: m for m in body["by_member"]}

        self.assertEqual(
            [m["name"] for m in body["by_member"]],
            ["ana", "ben", "lead", "ivy"],
        )
        expected = {
            # name: (seconds, hours, previous_seconds, previous_hours,
            #        change_seconds, change_hours)
            "ana": (16200, 4.5, 7200, 2.0, 9000, 2.5),
            "ben": (7200, 2.0, 10800, 3.0, -3600, -1.0),
            "lead": (1800, 0.5, 3600, 1.0, -1800, -0.5),
            "ivy": (0, 0.0, 0, 0.0, 0, 0.0),
        }
        for name, values in expected.items():
            with self.subTest(member=name):
                member = by_name[name]
                self.assertEqual(
                    (
                        member["seconds"],
                        member["hours"],
                        member["previous_seconds"],
                        member["previous_hours"],
                        member["change_seconds"],
                        member["change_hours"],
                    ),
                    values,
                )
        self.assertEqual(by_name["ana"]["user_id"], str(self.ana.id))

    def test_hours_per_project_with_unassigned_last(self):
        body = self.get()
        self.assertEqual(
            [
                (
                    p["project_id"],
                    p["name"],
                    p["seconds"],
                    p["hours"],
                    p["previous_seconds"],
                    p["previous_hours"],
                )
                for p in body["by_project"]
            ],
            [
                (self.proj_x.id, "Project X", 18000, 5.0, 10800, 3.0),
                (self.proj_y.id, "Project Y", 5400, 1.5, 10800, 3.0),
                (None, "Unassigned", 1800, 0.5, 0, 0.0),
            ],
        )

    def test_unassigned_is_listed_last_even_when_it_has_the_most_hours(self):
        # +20h with no project: 1800 + 72000 = 73800 s, more than Project X.
        self.make_entry(self.ana, self.t2, utc(2026, 11, 27, 9), 72000)
        body = self.get()
        self.assertEqual(
            [p["name"] for p in body["by_project"]],
            ["Project X", "Project Y", "Unassigned"],
        )
        self.assertEqual(body["by_project"][-1]["seconds"], 73800)

    def test_week_over_week(self):
        body = self.get()
        self.assertEqual(
            body["week_over_week"],
            {
                "current_seconds": 25200,
                "current_hours": 7.0,
                "previous_seconds": 21600,
                "previous_hours": 6.0,
                "change_seconds": 3600,
                "change_hours": 1.0,
                "change_percent": 16.67,
            },
        )

    def test_joins_do_not_inflate_totals(self):
        # Four members and two projects: a naive "join members, join
        # projects, SUM" would multiply the totals. Every breakdown must add
        # up to exactly the same total.
        body = self.get()
        total = body["total_seconds"]
        self.assertEqual(sum(m["seconds"] for m in body["by_member"]), total)
        self.assertEqual(sum(p["seconds"] for p in body["by_project"]), total)
        previous_total = body["week_over_week"]["previous_seconds"]
        self.assertEqual(
            sum(m["previous_seconds"] for m in body["by_member"]),
            previous_total,
        )
        self.assertEqual(
            sum(p["previous_seconds"] for p in body["by_project"]),
            previous_total,
        )

    def test_other_teams_and_personal_boards_are_excluded(self):
        # If Beta's 5h or ana's personal 4h leaked in, the total would not be
        # exactly 25200.
        self.assertEqual(self.get()["total_seconds"], 25200)

    def test_percent_change_is_null_when_there_was_no_previous_time(self):
        body = self.get(params={"week_of": "2026-11-18"})
        # Week of 16 Nov has 21600 s; the week before has none.
        wow = body["week_over_week"]
        self.assertEqual(wow["current_seconds"], 21600)
        self.assertEqual(wow["previous_seconds"], 0)
        self.assertEqual(wow["change_seconds"], 21600)
        self.assertIsNone(wow["change_percent"])

    def test_empty_week(self):
        body = self.get(params={"week_of": "2026-01-07"})
        self.assertEqual(body["total_seconds"], 0)
        self.assertEqual(body["by_project"], [])
        self.assertEqual(len(body["by_member"]), 4)
        self.assertTrue(all(m["seconds"] == 0 for m in body["by_member"]))
        self.assertIsNone(body["week_over_week"]["change_percent"])

    def test_former_member_hours_still_count_towards_the_total(self):
        from teams.models import TeamMember

        TeamMember.objects.filter(team=self.alpha, user=self.ben).delete()
        body = self.get()
        self.assertEqual(body["total_seconds"], 25200)
        self.assertIn("ben", [m["name"] for m in body["by_member"]])

    def test_invalid_week_of_is_400(self):
        self.auth(self.lead)
        response = self.client.get(url(self.alpha.id), {"week_of": "nope"})
        self.assertEqual(response.status_code, 400)

    @override_settings(REPORT_TIMEZONE="Africa/Lagos")
    def test_uses_report_timezone_for_the_week(self):
        # Lagos Monday 00:00 is Sunday 23:00 UTC, so the week starts an hour
        # earlier than in UTC; none of the fixture entries sit near that edge,
        # so the totals are unchanged. This pins that the setting is honoured.
        body = self.get()
        self.assertEqual(body["week"]["timezone"], "Africa/Lagos")
        self.assertEqual(body["total_seconds"], 25200)
