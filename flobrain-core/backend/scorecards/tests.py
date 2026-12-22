from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from tasks.models import Board, Task, TaskComment, TaskProgressUpdate, TaskUpdateAttachment
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from time_tracking.periods import report_week
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

from .models import Scorecard

LIST = "/api/scorecards/"
FULL_RATINGS = {"quality": "4", "team-goals": "3", "initiative": "3", "learning": "2",
                "collaboration": "3", "communication": "no", "mentorship": "2"}


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class Base(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.ada = make_user("ada")
        self.ben = make_user("ben")
        self.member = make_user("member")
        self.other_lead = make_user("otherlead")
        self.other_intern = make_user("otherintern")

        self.team = Team.objects.create(name="Design", department="Product", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.ada, role="intern")
        TeamMember.objects.create(team=self.team, user=self.ben, role="intern")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        self.other = Team.objects.create(name="Other", created_by=self.other_lead)
        TeamMember.objects.create(team=self.other, user=self.other_lead, role="lead")
        TeamMember.objects.create(team=self.other, user=self.other_intern, role="intern")
        self.week = report_week()

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def url(self, user, submit=False):
        return f"{LIST}{user.id}/" + ("submit/" if submit else "")

    def card(self, intern, week_start, status="submitted", overall="3.00", **kw):
        return Scorecard.objects.create(
            intern=intern, team=self.team, week_start=week_start, reviewer=self.lead,
            status=status, overall_score=Decimal(overall) if overall else None, **kw)

    def complete_payload(self, **overrides):
        payload = {
            "ratings": dict(FULL_RATINGS),
            "comments": {"quality": "Shipped the spec early."},
            "decisions": {"deliverables": "confirm", "hours": "confirm", "tasks": "confirm", "meetings": "confirm",
                          "flags": "flag"},
            "strengths": "Fast",
            "focus": "Testing",
        }
        payload.update(overrides)
        return payload


class AccessTests(Base):
    def test_requires_auth(self):
        self.assertEqual(self.client.get(LIST).status_code, 401)
        self.assertEqual(self.client.get(self.url(self.ada)).status_code, 401)
        self.assertEqual(self.client.put(self.url(self.ada), {}, format="json").status_code, 401)

    def test_non_lead_gets_403_on_list(self):
        self.auth(self.member)
        self.assertEqual(self.client.get(LIST).status_code, 403)

    def test_other_teams_intern_is_404(self):
        self.auth(self.lead)
        self.assertEqual(self.client.get(self.url(self.other_intern)).status_code, 404)
        self.assertEqual(
            self.client.put(self.url(self.other_intern), {"focus": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.get(f"{LIST}00000000-0000-0000-0000-000000000001/").status_code, 404)

    def test_member_cannot_see_intern(self):
        self.auth(self.member)
        self.assertEqual(self.client.get(self.url(self.ada)).status_code, 404)

    def test_bad_team_and_week(self):
        self.auth(self.lead)
        self.assertEqual(self.client.get(LIST, {"team_id": self.other.id}).status_code, 404)
        self.assertEqual(self.client.get(LIST, {"team_id": "x"}).status_code, 400)
        future = (self.week.end_date + timedelta(days=1)).isoformat()
        for week in ("yesterday", "2026-13-01", future, "2020-01-01"):
            self.assertEqual(self.client.get(LIST, {"week": week}).status_code, 400, week)
        self.assertEqual(self.client.get(self.url(self.ada), {"week": future}).status_code, 400)

    def test_admin_sees_all_teams(self):
        admin = make_user("admin")
        UserRole.objects.create(user=admin, role=Role.objects.get_or_create(name="admin")[0])
        self.auth(admin)
        names = {r["name"] for r in self.client.get(LIST).json()["interns"]}
        self.assertEqual(names, {"ada", "ben", "otherintern"})

    def test_intern_sees_own_submitted_only(self):
        self.auth(self.ada)
        self.assertEqual(self.client.get(self.url(self.ada)).status_code, 404)
        self.card(self.ada, self.week.start_date, status="draft", overall=None)
        self.assertEqual(self.client.get(self.url(self.ada)).status_code, 404)
        Scorecard.objects.update(status="submitted", overall_score=Decimal("3"))
        response = self.client.get(self.url(self.ada))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "Submitted")
        self.assertEqual(self.client.put(self.url(self.ada), {"focus": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.get(self.url(self.ben)).status_code, 404)


class ListTests(Base):
    def test_stats_ranks_and_hours(self):
        start = max(self.week.start, timezone.now() - timedelta(hours=3))
        TimeEntry.objects.create(user=self.ada, start_time=start, end_time=start + timedelta(hours=2),
                                 duration=7200, status="completed")
        carl = make_user("carl")
        TeamMember.objects.create(team=self.team, user=carl, role="intern")
        self.card(self.ada, self.week.start_date, overall="3.50", decisions={"hours": "flag"})
        self.card(self.ben, self.week.start_date, overall="3.50")
        dan = make_user("dan")
        TeamMember.objects.create(team=self.team, user=dan, role="intern")
        self.card(dan, self.week.start_date, overall="2.00")
        self.card(carl, self.week.start_date, status="draft", overall=None,
                  decisions={"tasks": "flag", "flags": "flag"})
        self.auth(self.lead)
        data = self.client.get(LIST).json()
        rows = {r["name"]: r for r in data["interns"]}
        self.assertEqual(data["stats"], {"interns_to_score": 4, "submitted": 3, "drafts": 1,
                                         "flags_raised": 3})
        self.assertEqual((rows["ada"]["rank"], rows["ben"]["rank"], rows["dan"]["rank"]), (1, 1, 3))
        self.assertIsNone(rows["carl"]["rank"])
        self.assertEqual(rows["carl"]["status"], "Draft")
        self.assertEqual(rows["ada"]["hours"], 2.0)
        self.assertEqual(rows["ada"]["department"], "Product")
        self.assertEqual(rows["ada"]["team_id"], self.team.id)
        self.assertIn("–", data["week"]["label"])

    def test_not_started_and_previous_week(self):
        self.auth(self.lead)
        data = self.client.get(LIST, {"week": (self.week.start_date - timedelta(days=7)).isoformat()}).json()
        self.assertEqual({r["status"] for r in data["interns"]}, {"Not started"})
        self.assertEqual(data["week"]["start"], (self.week.start_date - timedelta(days=7)).isoformat())


class DetailTests(Base):
    def test_tracked_metrics_from_live_data(self):
        board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        task = Task.objects.create(title="T", board=board, created_by=self.lead)
        Task.objects.filter(id=task.id).update(status="done", completed_by=self.ada,
                                               completed_at=timezone.now())
        update = TaskProgressUpdate.objects.create(task=task, author=self.ada, progress="p")
        TaskUpdateAttachment.objects.create(update=update, file="task_updates/x/a", original_name="a.pdf",
                                            content_type="application/pdf", size=10)
        TaskUpdateAttachment.objects.create(update=update, file="task_updates/x/b", original_name="b.pdf",
                                            content_type="application/pdf", size=10)
        TaskProgressUpdate.objects.create(task=task, author=self.ada, progress="no files")
        TaskComment.objects.create(task=task, author=self.ada, body="stuck", kind="blocker")
        TaskComment.objects.create(task=task, author=self.ada, body="q", kind="question")
        self.auth(self.lead)
        data = self.client.get(self.url(self.ada)).json()
        values = {row["id"]: row["value"] for row in data["tracked"]}
        self.assertEqual(values, {"deliverables": "1", "hours": "0h", "tasks": "1",
                                  "reviews": None, "meetings": "0", "flags": "1"})
        reviews = next(r for r in data["tracked"] if r["id"] == "reviews")
        self.assertEqual((reviews["source"], reviews["note"]), ("GitHub", "not connected"))
        self.assertEqual(data["status"], "Not started")
        self.assertIsNone(data["summary"]["overall"])

    def test_meetings_metric_counts_attended_calendar_meetings(self):
        from calendar_app.models import CalendarEvent, MeetingAttendee

        day = self.week.start_date
        accepted = CalendarEvent.objects.create(
            title="Standup", event_type="meeting", date=day, start_time="09:00", end_time="09:15",
            owner=self.lead, recurrence="FREQ=DAILY;COUNT=2",
        )
        MeetingAttendee.objects.create(event=accepted, user=self.ada, response_status="accepted")
        declined = CalendarEvent.objects.create(
            title="Retro", event_type="meeting", date=day, start_time="10:00", end_time="11:00", owner=self.lead,
        )
        MeetingAttendee.objects.create(event=declined, user=self.ada, response_status="declined")
        CalendarEvent.objects.create(
            title="Gym", event_type="life", date=day, start_time="18:00", end_time="19:00", owner=self.ada,
        )
        self.auth(self.lead)
        values = {row["id"]: row for row in self.client.get(self.url(self.ada)).json()["tracked"]}
        self.assertEqual(values["meetings"]["value"], "2")
        self.assertNotIn("note", values["meetings"])

    def test_save_draft_merges_and_sanitises(self):
        self.auth(self.lead)
        response = self.client.put(self.url(self.ada), {
            "ratings": {"quality": "4"},
            "comments": {"quality": "<b>Great</b><script>alert(1)</script> work"},
            "strengths": '<img src=x onerror="alert(1)">Fast',
        }, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["status"], "Draft")
        self.assertEqual(data["comments"]["quality"], "Great work")
        self.assertEqual(data["strengths"], "Fast")
        self.assertEqual(data["summary"]["overall"], 4.0)
        self.assertEqual(data["summary"]["level"], "Exceeding")
        response = self.client.put(self.url(self.ada), {"focus": "<script>x</script>Tests"}, format="json")
        data = response.json()
        self.assertEqual(data["focus"], "Tests")
        self.assertEqual(data["ratings"], {"quality": "4"})  # kept
        self.assertEqual(Scorecard.objects.count(), 1)

    def test_draft_validation(self):
        self.auth(self.lead)
        for body in (
            {"ratings": {"quality": "5"}},
            {"ratings": {"hacking": "3"}},
            {"ratings": "4"},
            {"decisions": {"hours": "maybe"}},
            {"decisions": {"salary": "confirm"}},
            {"comments": {"quality": "x" * 1001}},
            {"focus": "x" * 2001},
            {"focus": 3},
            {"overall_score": 4},
        ):
            self.assertEqual(self.client.put(self.url(self.ada), body, format="json").status_code, 400, body)
        self.assertFalse(Scorecard.objects.exists())

    def test_submit_rules(self):
        self.auth(self.lead)
        response = self.client.post(self.url(self.ada, submit=True), {
            "ratings": {"quality": "4", "learning": "1"}, "decisions": {"hours": "confirm"}}, format="json")
        self.assertEqual(response.status_code, 400)
        missing = response.json()["missing"]
        self.assertEqual(set(missing["ratings"]),
                         {"team-goals", "initiative", "collaboration", "communication", "mentorship"})
        self.assertEqual(set(missing["comments"]), {"quality", "learning"})
        self.assertEqual(set(missing["decisions"]), {"deliverables", "tasks", "meetings", "flags"})
        self.assertTrue(missing["focus"])
        self.assertFalse(Scorecard.objects.exists())

    def test_submit_then_read_only(self):
        self.auth(self.lead)
        response = self.client.post(self.url(self.ada, submit=True), self.complete_payload(), format="json")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["status"], "Submitted")
        # (4+3+3+2+3+2)/6 = 2.83 ("no" is not counted)
        self.assertEqual(data["summary"]["overall"], 2.83)
        self.assertEqual(data["summary"]["sections"], {"work": 3.5, "growth": 2.5, "people": 2.5})
        self.assertEqual(data["summary"]["level"], "Meeting")
        self.assertEqual(data["rank"], 1)
        card = Scorecard.objects.get()
        self.assertEqual(card.overall_score, Decimal("2.83"))
        self.assertEqual(self.client.put(self.url(self.ada), {"focus": "x"}, format="json").status_code, 409)
        self.assertEqual(
            self.client.post(self.url(self.ada, submit=True), {}, format="json").status_code, 409)

    def test_delta_and_trend_across_weeks(self):
        prev = self.week.start_date - timedelta(days=7)
        self.card(self.ada, prev - timedelta(days=14), overall="2.00")
        self.card(self.ada, prev, overall="2.50")
        self.auth(self.lead)
        response = self.client.post(self.url(self.ada, submit=True), self.complete_payload(), format="json")
        summary = response.json()["summary"]
        self.assertEqual(summary["delta_vs_last"], 0.33)
        self.assertEqual([t["overall"] for t in summary["trend"]], [2.0, 2.5, 2.83])
        self.assertEqual(summary["trend"][-1]["week_start"], self.week.start_date.isoformat())

    def test_team_id_picks_team(self):
        second = Team.objects.create(name="Alpha", created_by=self.lead)
        TeamMember.objects.create(team=second, user=self.lead, role="lead")
        TeamMember.objects.create(team=second, user=self.ada, role="intern")
        self.auth(self.lead)
        self.assertEqual(self.client.get(self.url(self.ada)).json()["team_id"], second.id)  # first by name
        data = self.client.get(self.url(self.ada), {"team_id": self.team.id}).json()
        self.assertEqual(data["team_id"], self.team.id)
        self.assertEqual(self.client.get(self.url(self.ada), {"team_id": self.other.id}).status_code, 404)


class PdfExportTests(Base):
    def pdf_url(self, user):
        return f"{LIST}{user.id}/pdf/"

    def test_requires_auth(self):
        self.assertEqual(self.client.get(self.pdf_url(self.ada)).status_code, 401)

    def test_lead_exports_pdf_with_markup_in_comments(self):
        self.card(self.ada, self.week.start_date, status="draft", overall=None,
                  ratings=dict(FULL_RATINGS),
                  comments={"quality": '<font size="90">big</font> & <b>unclosed <para>'},
                  strengths="<script>alert(1)</script>", focus="Line one\nLine two")
        self.auth(self.lead)
        response = self.client.get(self.pdf_url(self.ada))
        self.assertEqual(response.status_code, 200, response.content[:200])
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(
            response["Content-Disposition"],
            f'attachment; filename="scorecard-ada-{self.week.start_date.isoformat()}.pdf"',
        )

    def test_not_started_card_still_exports(self):
        self.auth(self.lead)
        response = self.client.get(self.pdf_url(self.ben))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_outsiders_get_404(self):
        self.auth(self.other_lead)
        self.assertEqual(self.client.get(self.pdf_url(self.ada)).status_code, 404)
        self.auth(self.member)
        self.assertEqual(self.client.get(self.pdf_url(self.ada)).status_code, 404)

    def test_intern_exports_own_submitted_only(self):
        self.auth(self.ada)
        self.assertEqual(self.client.get(self.pdf_url(self.ada)).status_code, 404)
        self.card(self.ada, self.week.start_date, ratings=dict(FULL_RATINGS))
        response = self.client.get(self.pdf_url(self.ada))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_filename_is_ascii_slug(self):
        from .pdf import pdf_filename
        self.assertEqual(pdf_filename('Zoë "x"; rm -rf /', self.week.start_date),
                         f"scorecard-zoe-x-rm-rf-{self.week.start_date.isoformat()}.pdf")
        self.assertEqual(pdf_filename("李", self.week.start_date),
                         f"scorecard-intern-{self.week.start_date.isoformat()}.pdf")
