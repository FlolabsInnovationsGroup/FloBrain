"""Row-lock behaviour. SQLite has no row locks, so these only run on PostgreSQL:

    DB_ENGINE=postgresql python manage.py test rewards.test_concurrency
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import sleep
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import Client, TransactionTestCase, override_settings, skipUnlessDBFeature
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User

from . import services
from .models import FloCashTransaction, MerchItem, Recognition, Redemption
from .services import get_flo_cash_balance


def in_parallel(calls):
    """Run the callables at the same moment, each on its own connection."""
    barrier = Barrier(len(calls))

    def run(call):
        try:
            barrier.wait()
            return call()
        finally:
            connection.close()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


@skipUnlessDBFeature("has_select_for_update")
class RewardsConcurrencyTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.ada, self.ben = (
            User.objects.create(
                username=name, email=f"{name}@example.test", password_hash="x"
            )
            for name in ("ada", "ben")
        )
        team = Team.objects.create(name="Robotics", created_by=self.ada)
        for user in (self.ada, self.ben):
            TeamMember.objects.create(team=team, user=user, role="intern")

    def post(self, user, url, body):
        client = APIClient(raise_request_exception=False)
        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )
        return client.post(url, body, format="json").status_code

    def nominate(self, nominator, nominee, title):
        return self.post(nominator, "/api/recognitions/", {
            "nominee_id": str(nominee.id),
            "category": "guidance",
            "title": title,
            "message": "Thanks",
        })

    @override_settings(RECOGNITION_WEEKLY_LIMIT=3)
    def test_weekly_limit_holds(self):
        codes = in_parallel([
            lambda i=i: self.nominate(self.ada, self.ben, f"No. {i}") for i in range(8)
        ])
        self.assertEqual(sorted(codes), [201] * 3 + [429] * 5)

    def test_double_submit_is_stored_once(self):
        codes = in_parallel([lambda: self.nominate(self.ada, self.ben, "Same")] * 4)
        self.assertEqual(sorted(codes), [201] + [409] * 3)
        self.assertEqual(Recognition.objects.count(), 1)

    @override_settings(RECOGNITION_WEEKLY_LIMIT=1000)
    def test_nominating_each_other_does_not_deadlock(self):
        for i in range(20):
            codes = in_parallel([
                lambda: self.nominate(self.ada, self.ben, f"No. {i}"),
                lambda: self.nominate(self.ben, self.ada, f"No. {i}"),
            ])
            self.assertEqual(codes, [201, 201])

    @override_settings(RECOGNITION_FLO_CASH_REWARD=50)
    def test_approval_pays_once(self):
        self.nominate(self.ada, self.ben, "Once")
        recognition = Recognition.objects.get()
        results = in_parallel([lambda: services.approve(recognition.pk)] * 4)
        self.assertEqual(sorted(results), [False, False, False, True])
        self.assertEqual(FloCashTransaction.objects.count(), 1)

    def test_balance_and_stock_cannot_be_overspent(self):
        for user, amount in ((self.ada, 150), (self.ben, 1000)):
            FloCashTransaction.objects.create(
                user=user, amount=amount, type="earned", reason="Test"
            )
        item = MerchItem.objects.create(name="Mug", category="desk", price=100, stock=3)
        codes = in_parallel([
            lambda user=user: self.post(
                user, "/api/flo-cash/redeem/", {"item_id": str(item.id)}
            )
            for user in [self.ada, self.ben] * 4
        ])
        self.assertEqual(sorted(codes), [201] * 3 + [400] * 5)
        item.refresh_from_db()
        self.assertEqual(item.stock, 0)
        self.assertLessEqual(Redemption.objects.filter(user=self.ada).count(), 1)

    def credit(self, user, amount):
        FloCashTransaction.objects.create(
            user=user, amount=amount, type="earned", reason="Test"
        )

    def test_rejecting_twice_at_once_refunds_once(self):
        item = MerchItem.objects.create(name="Mug", category="desk", price=100, stock=0)
        redemption = Redemption.objects.create(user=self.ada, item=item, price_paid=100)
        results = in_parallel(
            [lambda: services.move_redemption(redemption.pk, "rejected")] * 4
        )
        self.assertEqual(sorted(results), [False, False, False, True])
        item.refresh_from_db()
        self.assertEqual(item.stock, 1)
        self.assertEqual(get_flo_cash_balance(self.ada), 100)

    def test_refund_while_the_member_redeems_does_not_deadlock(self):
        self.credit(self.ada, 100_000)
        item = MerchItem.objects.create(name="Mug", category="desk", price=1, stock=1000)
        for _ in range(20):
            redemption = Redemption.objects.create(user=self.ada, item=item, price_paid=1)
            results = in_parallel([
                lambda: services.move_redemption(redemption.pk, "rejected"),
                lambda: self.post(
                    self.ada, "/api/flo-cash/redeem/", {"item_id": str(item.id)}
                ),
            ])
            self.assertEqual(results, [True, 201])
        item.refresh_from_db()
        self.assertEqual(item.stock, 1000)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_overlapping_adjustments_cannot_go_below_zero(self):
        staff = get_user_model().objects.create_superuser("root", "r@example.test", "x")
        item = MerchItem.objects.create(name="Mug", category="desk", price=100, stock=9)
        self.credit(self.ada, 100)
        clients = [Client(), Client()]
        for client in clients:
            client.force_login(staff)

        def adjust(client):
            # 302: saved. 200: the form again, with an error.
            return client.post("/admin/rewards/flocashtransaction/add/", {
                "user": str(self.ada.pk), "amount": -100,
                "type": "adjustment", "reason": "Correction",
            }).status_code

        def redeem_a_moment_later():
            sleep(0.2)
            return self.post(
                self.ada, "/api/flo-cash/redeem/", {"item_id": str(item.id)}
            )

        def slow_balance(user):
            # Hold the gap between check and save open, so the others land in it.
            balance = get_flo_cash_balance(user)
            sleep(0.6)
            return balance

        with patch.object(services, "get_flo_cash_balance", slow_balance):
            codes = in_parallel([lambda c=c: adjust(c) for c in clients])
            self.assertEqual(sorted(codes), [200, 302])
            self.assertEqual(get_flo_cash_balance(self.ada), 0)

            self.credit(self.ada, 100)
            codes = in_parallel([lambda: adjust(clients[0]), redeem_a_moment_later])
            self.assertEqual(codes, [302, 400])
            self.assertEqual(get_flo_cash_balance(self.ada), 0)
