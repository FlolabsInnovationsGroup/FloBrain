import uuid
from datetime import timedelta

from django.contrib.admin.sites import site
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from notifications.models import Notification
from teams.models import Team, TeamMember
from time_tracking.periods import report_week
from users.jwt_utils import make_access_token
from users.models import Role, User

from . import services
from .models import FloCashTransaction, Recognition

URL = "/api/recognitions/"


def make_user(name):
    return User.objects.create(
        username=name, email=f"{name}@example.test", password_hash="x"
    )


class RecognitionAPITests(TestCase):
    def setUp(self):
        cache.clear()  # throttle counters
        self.client = APIClient()
        self.user = make_user("ada")
        self.teammate = make_user("ben")
        self.other_team_user = make_user("cleo")
        team = Team.objects.create(name="Robotics", created_by=self.user)
        other_team = Team.objects.create(name="Design", created_by=self.other_team_user)
        for member, its_team in (
            (self.user, team),
            (self.teammate, team),
            (self.other_team_user, other_team),
        ):
            TeamMember.objects.create(team=its_team, user=member, role="intern")
        self.auth(self.user)

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def payload(self, **changes):
        return {
            "nominee_id": str(self.teammate.id),
            "category": "guidance",
            "title": "Taught me ROS",
            "message": "Patient walkthroughs.",
            **changes,
        }

    def nominate(self, **changes):
        return self.client.post(URL, self.payload(**changes), format="json")

    def recognise(self, nominee, nominator=None, status="approved", **fields):
        return Recognition.objects.create(
            nominator=nominator or self.user,
            nominee=nominee,
            category="motivation",
            title="Great work",
            message="Thanks",
            status=status,
            **fields,
        )

    # --- Permissions ---

    def test_requires_authentication(self):
        self.client.credentials()
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.nominate().status_code, 401)
        self.assertEqual(Recognition.objects.count(), 0)

    def test_only_teammates_can_be_nominated(self):
        outsider = self.nominate(nominee_id=str(self.other_team_user.id))
        missing = self.nominate(nominee_id=str(uuid.uuid4()))
        self.assertEqual(outsider.status_code, 400)
        # The two answers must not reveal which accounts exist.
        self.assertEqual(outsider.data, missing.data)

    def test_admins_and_global_team_leads_can_nominate_anyone(self):
        for role in ("admin", "team_lead"):
            with self.subTest(role=role):
                self.user.roles.set([Role.objects.get_or_create(name=role)[0]])
                response = self.nominate(
                    nominee_id=str(self.other_team_user.id), title=role
                )
                self.assertEqual(response.status_code, 201)

    def test_account_without_a_team_only_sees_its_own_recognitions(self):
        self.recognise(self.teammate)
        newcomer = make_user("newcomer")
        self.auth(newcomer)
        body = self.client.get(URL).data
        self.assertEqual(body["recognitions"], [])
        self.assertEqual(body["mostRecognised"], [])

        self.recognise(newcomer)
        self.assertEqual(len(self.client.get(URL).data["recognitions"]), 1)

    # --- Nominating ---

    def test_nomination_waits_for_approval(self):
        response = self.nominate()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["nominationsLeftThisWeek"], 4)
        self.assertEqual(response.data["recognition"]["recipient"]["name"], "ben")

        body = self.client.get(URL).data
        self.assertEqual(body["recognitions"], [])
        self.assertEqual(body["you"]["nominationsSent"], 1)

    def test_self_nomination_is_refused(self):
        response = self.nominate(nominee_id=str(self.user.id))
        self.assertEqual(response.status_code, 400)
        self.assertIn("nominee_id", response.data)
        self.assertEqual(Recognition.objects.count(), 0)

    def test_missing_fields_are_all_reported(self):
        response = self.client.post(URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            set(response.data), {"nominee_id", "category", "title", "message"}
        )

    def test_invalid_values_are_refused(self):
        for field, value in (
            ("nominee_id", "not-a-uuid"),
            ("category", "best-hair"),
            ("title", "   "),
            ("title", "x" * 101),
            ("message", "<script>alert(1)</script>"),
            ("message", "x" * 501),
        ):
            with self.subTest(field=field, value=value[:20]):
                response = self.nominate(**{field: value})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(list(response.data), [field])

    def test_text_is_stored_as_plain_text(self):
        self.nominate(title="<b>Great</b>\nwork", message="Hi <img src=x onerror=a()>there")
        recognition = Recognition.objects.get()
        self.assertEqual(recognition.title, "Great work")
        self.assertEqual(recognition.message, "Hi there")

    @override_settings(RECOGNITION_WEEKLY_LIMIT=2)
    def test_weekly_limit(self):
        # Last week's nomination and other people's don't count.
        self.recognise(
            self.teammate, created_at=report_week().start - timedelta(seconds=1)
        )
        self.recognise(self.user, nominator=self.teammate)

        self.assertEqual(self.nominate(title="First").status_code, 201)
        services.reject(Recognition.objects.get(status="pending").pk)
        self.assertEqual(self.nominate(title="Second").status_code, 201)

        response = self.nominate(title="Third")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["code"], "nomination_limit_reached")
        self.assertEqual(
            self.client.get(URL).data["you"]["nominationsLeftThisWeek"], 0
        )

    def test_repeating_a_nomination_is_refused(self):
        self.assertEqual(self.nominate().status_code, 201)
        response = self.nominate()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "duplicate_nomination")
        self.assertEqual(Recognition.objects.count(), 1)

    def test_client_cannot_set_status_or_nominator(self):
        self.nominate(status="approved", nominator=str(self.teammate.id))
        recognition = Recognition.objects.get()
        self.assertEqual(recognition.status, "pending")
        self.assertEqual(recognition.nominator, self.user)

    @override_settings(RECOGNITION_FLO_CASH_REWARD=50)
    def test_pending_and_rejected_nominations_pay_nothing(self):
        self.nominate()
        self.assertEqual(FloCashTransaction.objects.count(), 0)
        services.reject(Recognition.objects.get().pk)
        self.assertEqual(FloCashTransaction.objects.count(), 0)

    def test_leading_one_team_does_not_open_other_teams(self):
        TeamMember.objects.filter(user=self.user).update(role="lead")
        response = self.nominate(nominee_id=str(self.other_team_user.id))
        self.assertEqual(response.status_code, 400)

    @override_settings(RECOGNITION_REQUIRES_APPROVAL=False)
    def test_without_approval_it_is_published_at_once(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.nominate()
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(len(self.client.get(URL).data["recognitions"]), 1)
        self.assertTrue(Notification.objects.filter(user=self.teammate).exists())

    # --- Approval and reward ---

    @override_settings(RECOGNITION_FLO_CASH_REWARD=50)
    def test_approval_notifies_and_pays_once(self):
        recognition = self.recognise(self.teammate, status="pending")
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(services.approve(recognition.pk))
            self.assertFalse(services.approve(recognition.pk))
            self.assertFalse(services.reject(recognition.pk))

        self.assertEqual(Notification.objects.filter(user=self.teammate).count(), 1)
        reward = FloCashTransaction.objects.get()
        self.assertEqual((reward.user, reward.amount), (self.user, 50))

        # Other earnings are not recognition earnings.
        FloCashTransaction.objects.create(
            user=self.user, amount=300, type="earned", reason="Challenge"
        )
        body = self.client.get(URL).data
        self.assertEqual(body["you"]["floCashEarned"], 50)
        self.assertEqual(body["nominationReward"], 50)

    def test_no_reward_by_default(self):
        services.approve(self.recognise(self.teammate, status="pending").pk)
        self.assertEqual(FloCashTransaction.objects.count(), 0)

    def test_admin_actions_only_touch_pending(self):
        pending = self.recognise(self.teammate, status="pending")
        rejected = self.recognise(self.teammate, status="rejected")
        admin = site._registry[Recognition]
        messages = []
        admin.message_user = lambda request, text: messages.append(text)
        self.addCleanup(admin.__dict__.pop, "message_user")

        admin.approve_selected(None, Recognition.objects.all())

        self.assertEqual(messages, ["1 recognition(s) approved."])
        pending.refresh_from_db()
        rejected.refresh_from_db()
        self.assertEqual((pending.status, rejected.status), ("approved", "rejected"))

    # --- Reading the wall ---

    def test_wall_shape_and_order(self):
        now = timezone.now()
        self.recognise(self.other_team_user, created_at=now - timedelta(minutes=2))
        self.recognise(self.user, nominator=self.teammate, created_at=now)
        self.recognise(self.teammate, status="pending")
        self.recognise(self.teammate, status="rejected")

        body = self.client.get(URL).data

        self.assertEqual(
            [r["recipient"]["name"] for r in body["recognitions"]], ["ada", "cleo"]
        )
        mine, theirs = body["recognitions"]
        self.assertEqual(
            mine,
            {
                "id": mine["id"],
                "recipient": {
                    "id": str(self.user.id), "name": "ada", "initials": "AD", "isYou": True,
                },
                "title": "Great work",
                "message": "Thanks",
                "nominatedBy": "ben",
                "sameTeam": True,
                "category": "motivation",
                "date": body["asOf"],
            },
        )
        self.assertFalse(theirs["recipient"]["isYou"])
        self.assertFalse(theirs["sameTeam"])
        self.assertEqual(body["you"]["receivedThisTerm"], 1)

    def test_most_recognised_counts_this_month(self):
        self.recognise(self.teammate)
        self.recognise(self.teammate)
        self.recognise(self.other_team_user)
        self.recognise(self.user, nominator=self.teammate, status="pending")
        self.recognise(self.user, nominator=self.teammate,
                       created_at=timezone.now() - timedelta(days=32))

        leaders = self.client.get(URL).data["mostRecognised"]
        self.assertEqual([(p["name"], p["count"]) for p in leaders], [("ben", 2), ("cleo", 1)])

    def test_pagination(self):
        for _ in range(3):
            self.recognise(self.teammate)
        body = self.client.get(URL, {"page_size": 2, "page": 2}).data
        self.assertEqual(len(body["recognitions"]), 1)
        self.assertEqual(body["pagination"]["count"], 3)
        self.assertEqual(self.client.get(URL, {"page": "x"}).status_code, 400)

    def test_wall_never_shows_an_email_address(self):
        nameless = User.objects.create(email="private.person@example.test", password_hash="x")
        self.recognise(nameless, nominator=nameless)
        response = self.client.get(URL)
        self.assertNotContains(response, "example.test")

    def test_wall_query_count_does_not_grow(self):
        self.recognise(self.teammate)
        with CaptureQueriesContext(connection) as few:
            self.client.get(URL)
        for _ in range(5):
            self.recognise(self.other_team_user, nominator=self.teammate)
        with self.assertNumQueries(len(few)):
            self.client.get(URL)
