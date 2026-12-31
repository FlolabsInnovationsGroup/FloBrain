
from django.test import TestCase
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import User

from .models import FloCashTransaction, MerchItem, Redemption


def make_user(name):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash="x",
    )


class FloCashAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("flo_cash_user")

        self.item = MerchItem.objects.create(
            name="Test Hoodie",
            category="apparel",
            price=100,
            stock=5,
            active=True,
        )

    def auth(self, user=None):
        user = user or self.user
        token = make_access_token(str(user.id))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

    def add_credits(self, amount=500):
        return FloCashTransaction.objects.create(
            user=self.user,
            amount=amount,
            type=FloCashTransaction.TYPE_EARNED,
            reason="Test reward",
        )

    def test_flo_cash_requires_authentication(self):
        response = self.client.get("/api/flo-cash/")

        self.assertEqual(response.status_code, 401)

    def test_get_balance_and_merch(self):
        self.add_credits(500)

        response = self.client.get("/api/flo-cash/")

        self.assertEqual(response.status_code, 401)

        self.auth()
        response = self.client.get("/api/flo-cash/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["balance"], 500)
        self.assertIn("earnedThisTerm", response.data)
        self.assertIn("transactions", response.data)
        self.assertIn("merch", response.data)

        self.assertEqual(len(response.data["merch"]), 1)
        self.assertEqual(response.data["merch"][0]["name"], "Test Hoodie")

    def test_balance_is_calculated_from_ledger(self):
        self.add_credits(500)

        FloCashTransaction.objects.create(
            user=self.user,
            amount=-100,
            type=FloCashTransaction.TYPE_REDEEMED,
            reason="Previous redemption",
        )

        self.auth()
        response = self.client.get("/api/flo-cash/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["balance"], 400)

    def test_successful_redemption(self):
        self.add_credits(500)
        self.auth()

        response = self.client.post(
            "/api/flo-cash/redeem/",
            {"item_id": str(self.item.id)},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["balance"], 400)

        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 4)

        self.assertEqual(
            FloCashTransaction.objects.filter(
                user=self.user,
                type=FloCashTransaction.TYPE_REDEEMED,
            ).count(),
            1,
        )

        self.assertEqual(
            Redemption.objects.filter(user=self.user).count(),
            1,
        )

    def test_redemption_fails_with_insufficient_balance(self):
        self.add_credits(50)
        self.auth()

        response = self.client.post(
            "/api/flo-cash/redeem/",
            {"item_id": str(self.item.id)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 5)
        self.assertEqual(Redemption.objects.count(), 0)

    def test_redemption_requires_item_id(self):
        self.auth()

        response = self.client.post(
            "/api/flo-cash/redeem/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_redemption_with_bad_item_id_is_refused(self):
        self.auth()

        for item_id, expected in (
            ("not-a-uuid", 400),
            ("00000000-0000-4000-8000-000000000000", 404),
        ):
            response = self.client.post(
                "/api/flo-cash/redeem/",
                {"item_id": item_id},
                format="json",
            )
            self.assertEqual(response.status_code, expected)
            self.assertIn("detail", response.data)

    def test_redemption_with_a_non_object_body_is_refused(self):
        self.auth()

        for body in ("[1]", '"text"', "null"):
            response = self.client.post(
                "/api/flo-cash/redeem/", body, content_type="application/json"
            )
            self.assertEqual(response.status_code, 400)

    def test_failed_redemption_changes_nothing(self):
        self.add_credits(50)
        self.auth()

        self.client.post(
            "/api/flo-cash/redeem/", {"item_id": str(self.item.id)}, format="json"
        )

        self.assertEqual(self.client.get("/api/flo-cash/").data["balance"], 50)
        self.assertEqual(FloCashTransaction.objects.count(), 1)

    def test_redemption_requires_authentication(self):
        response = self.client.post(
            "/api/flo-cash/redeem/", {"item_id": str(self.item.id)}, format="json"
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(Redemption.objects.count(), 0)

    def test_same_balance_cannot_be_spent_twice(self):
        self.add_credits(150)
        self.auth()

        codes = [
            self.client.post(
                "/api/flo-cash/redeem/",
                {"item_id": str(self.item.id)},
                format="json",
            ).status_code
            for _ in range(2)
        ]

        self.assertEqual(codes, [201, 400])
        self.assertEqual(Redemption.objects.count(), 1)

    def test_redemption_rejects_out_of_stock_item(self):
        self.add_credits(500)
        self.item.stock = 0
        self.item.save()

        self.auth()

        response = self.client.post(
            "/api/flo-cash/redeem/",
            {"item_id": str(self.item.id)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Redemption.objects.count(), 0)

    def test_redemption_rejects_inactive_item(self):
        self.add_credits(500)
        self.item.active = False
        self.item.save()

        self.auth()

        response = self.client.post(
            "/api/flo-cash/redeem/",
            {"item_id": str(self.item.id)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Redemption.objects.count(), 0)
