"""Rules for recognitions, redemptions and the Flo Cash ledger.

The nomination limit, approval and reward are settings (RECOGNITION_* in
settings.py). Lock order everywhere: user, then merch item.
"""
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from notifications.services import notify
from time_tracking.periods import report_week
from users.models import User

from .models import FloCashTransaction, MerchItem, Recognition, Redemption


class NominationLimitReached(Exception):
    pass


class DuplicateNomination(Exception):
    pass


def get_flo_cash_balance(user):
    result = FloCashTransaction.objects.filter(user=user).aggregate(
        balance=Sum("amount")
    )
    return result["balance"] or 0


def term_start():
    """Start of the current term. A term is the calendar year for now."""
    return timezone.make_aware(datetime(timezone.now().year, 1, 1))


def public_name(user):
    """A name safe to show to everyone: never the full email address."""
    return user.username or user.email.split("@")[0]


def nominations_left(user):
    # Every status counts, so a rejected nomination can't be resent all week.
    sent = Recognition.objects.filter(
        nominator=user, created_at__gte=report_week().start
    ).count()
    return max(0, settings.RECOGNITION_WEEKLY_LIMIT - sent)


@transaction.atomic
def nominate(nominator, nominee, *, category, title, message):
    # Lock the nominator so parallel requests can't slip past the limit.
    # no_key: inserting a recognition takes a KEY SHARE lock on the nominee, so
    # a full lock would deadlock two people nominating each other.
    User.objects.select_for_update(no_key=True).get(pk=nominator.pk)
    # A double click or a retry after a lost response, not a second nomination.
    if Recognition.objects.filter(
        nominator=nominator,
        nominee=nominee,
        category=category,
        title=title,
        message=message,
        created_at__gte=report_week().start,
    ).exists():
        raise DuplicateNomination
    if nominations_left(nominator) == 0:
        raise NominationLimitReached
    recognition = Recognition.objects.create(
        nominator=nominator,
        nominee=nominee,
        category=category,
        title=title,
        message=message,
    )
    if not settings.RECOGNITION_REQUIRES_APPROVAL:
        approve(recognition.pk)
        recognition.refresh_from_db()
    return recognition


def _review(recognition_id, status):
    """Move a pending recognition to ``status``. None if it isn't pending."""
    recognition = (
        Recognition.objects.select_for_update()
        .filter(pk=recognition_id, status=Recognition.STATUS_PENDING)
        .first()
    )
    if recognition is not None:
        recognition.status = status
        recognition.reviewed_at = timezone.now()
        recognition.save(update_fields=["status", "reviewed_at"])
    return recognition


@transaction.atomic
def approve(recognition_id):
    """Publish a pending recognition. Returns False if it was already reviewed."""
    recognition = _review(recognition_id, Recognition.STATUS_APPROVED)
    if recognition is None:
        return False

    if settings.RECOGNITION_FLO_CASH_REWARD > 0:
        FloCashTransaction.objects.create(
            user=recognition.nominator,
            amount=settings.RECOGNITION_FLO_CASH_REWARD,
            type=FloCashTransaction.TYPE_EARNED,
            reason="Peer nomination approved",
            recognition=recognition,
        )

    transaction.on_commit(
        lambda: notify(
            recognition.nominee,
            "recognition",
            "You were recognised",
            f"{public_name(recognition.nominator)} recognised you: {recognition.title}",
            link="/leaderboard/recognition",
        )
    )
    return True


@transaction.atomic
def reject(recognition_id):
    return _review(recognition_id, Recognition.STATUS_REJECTED) is not None


# Statuses a redemption may move to. Rejected is final (the money went back),
# and so is fulfilled (the member has the item).
REDEMPTION_STEPS = {
    Redemption.STATUS_REQUESTED: {
        Redemption.STATUS_APPROVED,
        Redemption.STATUS_FULFILLED,
        Redemption.STATUS_REJECTED,
    },
    Redemption.STATUS_APPROVED: {
        Redemption.STATUS_FULFILLED,
        Redemption.STATUS_REJECTED,
    },
}


@transaction.atomic
def move_redemption(redemption_id, status):
    """Move a redemption to ``status``. Rejecting returns the Flo Cash and stock.

    Returns False, changing nothing, if it can't move there from where it is.
    """
    redemption = Redemption.objects.select_for_update().get(pk=redemption_id)
    if status not in REDEMPTION_STEPS.get(redemption.status, ()):
        return False
    redemption.status = status
    redemption.save(update_fields=["status", "updated_at"])

    if status == Redemption.STATUS_REJECTED:
        # Redeeming locks the user and then the item. Same order here, or a
        # member redeeming during the refund could deadlock with it.
        user = User.objects.select_for_update().get(pk=redemption.user_id)
        item = MerchItem.objects.select_for_update().get(pk=redemption.item_id)
        item.stock += 1
        item.save(update_fields=["stock", "updated_at"])
        # An adjustment, so a refund doesn't count as Flo Cash earned this term.
        FloCashTransaction.objects.create(
            user=user,
            amount=redemption.price_paid,
            type=FloCashTransaction.TYPE_ADJUSTMENT,
            reason=f"Refund: {item.name}"[:255],
        )
    return True
