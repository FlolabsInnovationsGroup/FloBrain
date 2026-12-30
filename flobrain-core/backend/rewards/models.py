
import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone


class FloCashTransaction(models.Model):
    TYPE_EARNED = "earned"
    TYPE_REDEEMED = "redeemed"
    TYPE_ADJUSTMENT = "adjustment"

    TYPE_CHOICES = [
        (TYPE_EARNED, "Earned"),
        (TYPE_REDEEMED, "Redeemed"),
        (TYPE_ADJUSTMENT, "Adjustment"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="flo_cash_transactions",
    )
    amount = models.IntegerField(
        help_text="Positive for credits, negative for spending.",
    )
    type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
    )
    reason = models.CharField(max_length=255)
    # Set on the nominator's reward for an approved recognition. One-to-one, so
    # a recognition can never be paid out twice.
    recognition = models.OneToOneField(
        "Recognition",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reward",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "flo_cash_transactions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(amount=0),
                name="flo_cash_amount_nonzero",
            ),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.amount} Flo Cash"


class MerchItem(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=100)
    price = models.PositiveIntegerField()
    image = models.URLField(max_length=2048, blank=True, default="")
    stock = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "merch_items"
        ordering = ["category", "name"]
        indexes = [
            models.Index(fields=["active", "category"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.price} Flo Cash)"


class Redemption(models.Model):
    STATUS_REQUESTED = "requested"
    STATUS_APPROVED = "approved"
    STATUS_FULFILLED = "fulfilled"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_REQUESTED, "Requested"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_FULFILLED, "Fulfilled"),
        (STATUS_REJECTED, "Rejected"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    user = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="redemptions",
    )
    item = models.ForeignKey(
        MerchItem,
        on_delete=models.PROTECT,
        related_name="redemptions",
    )
    price_paid = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_REQUESTED,
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "redemptions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.item.name}"


class Recognition(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    # Keep in step with RecognitionCategory in the website's
    # src/components/v2/leaderboard/types.ts.
    CATEGORY_CHOICES = [
        ("team-impact", "Team impact"),
        ("guidance", "Guidance"),
        ("availability", "Availability"),
        ("motivation", "Motivation"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    nominator = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="recognitions_given",
    )
    nominee = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="recognitions_received",
    )
    category = models.CharField(max_length=100, choices=CATEGORY_CHOICES)
    title = models.CharField(max_length=255)
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    reviewed_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recognitions_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "recognitions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["nominee", "status", "created_at"]),
            models.Index(fields=["nominator", "created_at"]),
        ]

    def __str__(self):
        return f"{self.nominator_id} recognized {self.nominee_id}"
