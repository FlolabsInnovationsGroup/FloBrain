"""
Meeting queries shared with other apps (dashboard, scorecards).
"""
from django.db.models import Q

from .models import CalendarEvent, MeetingAttendee
from .recurrence import occurrences_between


def visible_events(user):
    """Events the user organizes or is invited to."""
    return CalendarEvent.objects.filter(Q(owner=user) | Q(attendees__user=user)).distinct()


def meetings_attended(user, start_dt, end_dt):
    """How many meeting occurrences in [start_dt, end_dt) the user took part in.

    Counts meetings the user organized, or accepted, unless the organizer
    marked them absent (``attended=False``). Each occurrence of a recurring
    meeting counts once.
    """
    events = (
        CalendarEvent.objects.filter(event_type=CalendarEvent.TYPE_MEETING, date__lte=end_dt.date())
        .filter(
            Q(owner=user)
            | Q(
                attendees__user=user,
                attendees__response_status=MeetingAttendee.ACCEPTED,
            )
        )
        .distinct()
        .prefetch_related("attendees")
    )
    total = 0
    for event in events:
        mine = next((a for a in event.attendees.all() if a.user_id == user.id), None)
        if mine is not None and mine.attended is False:
            continue
        if event.owner_id != user.id and (mine is None or mine.response_status != MeetingAttendee.ACCEPTED):
            continue
        total += sum(1 for _ in occurrences_between(event, start_dt, end_dt))
    return total
