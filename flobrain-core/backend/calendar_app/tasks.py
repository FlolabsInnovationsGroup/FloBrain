
"""Celery tasks for sending calendar event reminders."""

import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from notifications.services import notify
from users.models import User

from meetings.models import MeetingReminder

from .models import CalendarEvent, CalendarReminderLog, MeetingAttendee
from .recurrence import occurrences

logger = logging.getLogger(__name__)

REMINDER_SWEEP_SECONDS = 60

# Retry reminders that failed to send for up to 15 minutes.
REMINDER_RETRY_MINUTES = 15

# Calendar reminder offsets can be up to 4 weeks.
REMINDER_LOOKAHEAD_DAYS = 30


def _reminder_recipients(event):
    """Return unique owner and non-declined attendee email addresses."""
    emails = set()

    if event.owner.email:
        emails.add(event.owner.email)

    attendees = MeetingAttendee.objects.filter(
        event=event,
    ).exclude(
        response_status=MeetingAttendee.DECLINED,
    ).select_related("user")

    for attendee in attendees:
        if attendee.user.email:
            emails.add(attendee.user.email)

    return sorted(emails)


def _send_event_reminder(
    event,
    occurrence_start,
    reminder_minutes,
    recipient,
):
    """Send a reminder once, protecting against overlapping task runs."""

    with transaction.atomic():
        # Lock the event row so another worker cannot send the same
        # reminder for this event at the same time.
        locked_event = CalendarEvent.objects.select_for_update().get(
            pk=event.pk
        )

        already_sent = CalendarReminderLog.objects.filter(
            event=locked_event,
            occurrence_start=occurrence_start,
            reminder_minutes=reminder_minutes,
            recipient_email=recipient,
        ).exists()

        if already_sent:
            return False

        subject = f"Reminder: {locked_event.title}"

        body = (
            f"Hello,\n\n"
            f"This is a reminder for your upcoming calendar event:\n\n"
            f"Event: {locked_event.title}\n"
            f"Date: {occurrence_start.strftime('%Y-%m-%d')}\n"
            f"Time: {occurrence_start.strftime('%H:%M %Z')}\n"
            f"Location: {locked_event.location or 'Not specified'}\n\n"
            f"{locked_event.description or ''}\n\n"
            f"FloBrain Calendar"
        )

        send_mail(
            subject=subject,
            message=body,
            from_email=settings.EMAIL_HOST_USER or None,
            recipient_list=[recipient],
            fail_silently=False,
        )

        CalendarReminderLog.objects.create(
            event=locked_event,
            occurrence_start=occurrence_start,
            reminder_minutes=reminder_minutes,
            recipient_email=recipient,
        )

        return True


def _create_calendar_reminder_notification(event, recipient):
    """Create a notification for a reminder recipient without breaking reminders."""
    try:
        reminder_user = User.objects.filter(
            email__iexact=recipient
        ).first()

        if not reminder_user:
            return

        notify(
            user=reminder_user,
            type="calendar_reminder",
            title="Calendar reminder",
            message=f'Your event "{event.title}" is coming up.',
            link=f"/calendar/events/{event.id}",
        )

    except Exception:
        logger.exception(
            "Could not create calendar reminder notification",
            extra={
                "event_id": event.id,
                "recipient": recipient,
            },
        )


@shared_task(ignore_result=True)
def send_calendar_reminders():
    """Send due reminders and retry recent failures."""
    now = timezone.now()

    retry_window_start = now - timedelta(
        minutes=REMINDER_RETRY_MINUTES
    )

    events = CalendarEvent.objects.filter(
        reminders__isnull=False,
    ).select_related(
        "owner",
    ).prefetch_related(
        "attendees__user",
    )

    for event in events:
        if not event.reminders:
            continue

        try:
            # Include upcoming events and recently passed occurrences.
            range_start = (now - timedelta(days=1)).date()
            range_end = (
                now + timedelta(days=REMINDER_LOOKAHEAD_DAYS)
            ).date()

            event_occurrences = occurrences(
                event,
                range_start,
                range_end,
            )

            recipients = _reminder_recipients(event)

            for _, occurrence_start, _ in event_occurrences:
                for reminder_minutes in event.reminders:
                    reminder_minutes = int(reminder_minutes)

                    reminder_at = occurrence_start - timedelta(
                        minutes=reminder_minutes
                    )

                    # Only send reminders that are currently due
                    # or have failed recently and are being retried.
                    if not (
                        retry_window_start <= reminder_at <= now
                    ):
                        continue

                    for recipient in recipients:
                        try:
                            sent = _send_event_reminder(
                                event,
                                occurrence_start,
                                reminder_minutes,
                                recipient,
                            )

                            if sent:
                                _create_calendar_reminder_notification(
                                    event,
                                    recipient,
                                )

                        except Exception:
                            logger.exception(
                                "Calendar reminder failed",
                                extra={
                                    "event_id": event.id,
                                    "recipient": recipient,
                                },
                            )

        except Exception:
            logger.exception(
                "Could not process calendar reminders",
                extra={"event_id": event.id},
            )

    _send_due_meeting_reminders(now, retry_window_start)


def _send_due_meeting_reminders(now, retry_window_start):
    """Email and notify only the user who asked to be reminded.

    ``CalendarReminderLog`` still blocks a second send for the same event,
    occurrence, minutes, and address. Deleting the ``MeetingReminder`` row
    does not remove a log entry that already went out.
    """
    # minutes_before is at most 30, so a due reminder's occurrence sits
    # between the retry window and 30 minutes from now.
    due = MeetingReminder.objects.filter(
        occurrence_start__gte=retry_window_start,
        occurrence_start__lte=now + timedelta(minutes=30),
    ).select_related("event", "user")

    for reminder in due:
        recipient = reminder.user.email
        if not recipient:
            continue

        reminder_at = reminder.occurrence_start - timedelta(
            minutes=reminder.minutes_before
        )
        if not (retry_window_start <= reminder_at <= now):
            continue

        try:
            sent = _send_event_reminder(
                reminder.event,
                reminder.occurrence_start,
                reminder.minutes_before,
                recipient,
            )
            if sent:
                notify(
                    user=reminder.user,
                    type="meeting_reminder",
                    title="Meeting reminder",
                    message=(
                        f'"{reminder.event.title}" starts in '
                        f"{reminder.minutes_before} minutes."
                    ),
                    link=f"/meetings/{reminder.event.id}",
                )
        except Exception:
            logger.exception(
                "Meeting reminder failed",
                extra={
                    "event_id": reminder.event_id,
                    "user_id": reminder.user_id,
                },
            )
