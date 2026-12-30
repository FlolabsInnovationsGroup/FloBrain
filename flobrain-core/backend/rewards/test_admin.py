"""Flo Cash rules enforced on the Django admin pages, through real requests."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from users.models import User

from .models import FloCashTransaction, MerchItem, Redemption
from .services import get_flo_cash_balance

LEDGER = "admin:rewards_flocashtransaction"
REDEMPTIONS = "admin:rewards_redemption"


@override_settings(SECURE_SSL_REDIRECT=False)
class RewardsAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(
            get_user_model().objects.create_superuser("root", "root@example.test", "x")
        )
        self.member = User.objects.create(
            username="ada", email="ada@example.test", password_hash="x"
        )
        self.item = MerchItem.objects.create(name="Mug", category="desk", price=60, stock=4)
        self.credit = self.ledger_row(100, "earned")

    def ledger_row(self, amount, kind):
        return FloCashTransaction.objects.create(
            user=self.member, amount=amount, type=kind, reason="Test"
        )

    def redeemed(self, status="requested"):
        """What a successful redeem leaves behind."""
        self.ledger_row(-60, "redeemed")
        return Redemption.objects.create(
            user=self.member, item=self.item, price_paid=60, status=status
        )

    def balance(self):
        return get_flo_cash_balance(self.member)

    def adjust(self, amount):
        return self.client.post(reverse(f"{LEDGER}_add"), {
            "user": str(self.member.pk),
            "amount": amount,
            "type": "adjustment",
            "reason": "Correction",
        })

    def run_action(self, action, *redemptions):
        return self.client.post(
            reverse(f"{REDEMPTIONS}_changelist"),
            {"action": action, "_selected_action": [str(r.pk) for r in redemptions]},
            follow=True,
        )

    # --- Rejecting refunds ---

    def test_reject_returns_flo_cash_and_stock_once(self):
        redemption = self.redeemed()
        self.assertEqual(self.balance(), 40)
        # A later price change must not change the refund.
        MerchItem.objects.update(price=999)

        self.assertContains(
            self.run_action("reject_selected", redemption), "1 redemption(s) rejected"
        )
        self.assertContains(self.run_action("reject_selected", redemption), "1 skipped")

        redemption.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(redemption.status, "rejected")
        self.assertEqual(self.balance(), 100)
        self.assertEqual(self.item.stock, 5)
        refund = FloCashTransaction.objects.get(reason="Refund: Mug")
        # Not "earned", or a refund would raise "Earned this term".
        self.assertEqual((refund.amount, refund.type), (60, "adjustment"))

    def test_approved_redemption_can_still_be_rejected(self):
        redemption = self.redeemed()
        self.run_action("approve_selected", redemption)
        self.assertEqual(self.balance(), 40)
        self.run_action("reject_selected", redemption)
        self.assertEqual(self.balance(), 100)

    def test_final_redemptions_do_not_move(self):
        for status in ("fulfilled", "rejected"):
            redemption = self.redeemed(status)
            before = self.balance()
            for action in ("approve_selected", "fulfil_selected", "reject_selected"):
                with self.subTest(status=status, action=action):
                    self.run_action(action, redemption)
                    redemption.refresh_from_db()
                    self.assertEqual(redemption.status, status)
                    self.assertEqual(self.balance(), before)

    def test_redemption_form_cannot_change_price_or_status(self):
        redemption = self.redeemed()
        self.client.post(
            reverse(f"{REDEMPTIONS}_change", args=[redemption.pk]),
            {"price_paid": 5000, "status": "rejected"},
        )
        redemption.refresh_from_db()
        self.assertEqual((redemption.price_paid, redemption.status), (60, "requested"))

    def test_uncharged_redemption_cannot_be_added(self):
        self.assertEqual(self.client.get(reverse(f"{REDEMPTIONS}_add")).status_code, 403)

    # --- The balance never goes below zero ---

    def test_adjustment_below_zero_is_refused(self):
        response = self.adjust(-101)
        self.assertContains(response, "This would make the balance negative")
        self.assertContains(response, "has 100 Flo Cash")
        self.assertEqual(self.balance(), 100)

    def test_adjustment_down_to_zero_and_up_is_allowed(self):
        self.assertEqual(self.adjust(-100).status_code, 302)
        self.assertEqual(self.balance(), 0)
        self.assertEqual(self.adjust(25).status_code, 302)
        self.assertEqual(self.balance(), 25)

    def test_ledger_rows_cannot_be_edited_or_deleted(self):
        change = reverse(f"{LEDGER}_change", args=[self.credit.pk])
        delete = reverse(f"{LEDGER}_delete", args=[self.credit.pk])
        self.assertEqual(self.client.get(change).status_code, 200)
        self.assertEqual(self.client.post(change, {"amount": -500}).status_code, 403)
        self.assertEqual(self.client.post(delete, {"post": "yes"}).status_code, 403)
        self.client.post(reverse(f"{LEDGER}_changelist"), {
            "action": "delete_selected",
            "_selected_action": [str(self.credit.pk)],
            "post": "yes",
        })
        self.assertEqual(self.balance(), 100)

    def test_user_with_a_ledger_can_still_be_deleted(self):
        self.client.post(
            reverse("admin:users_user_delete", args=[self.member.pk]), {"post": "yes"}
        )
        self.assertFalse(User.objects.filter(pk=self.member.pk).exists())
