"""
iCalendar (RFC 5545) export for calendar events.

- Text values are escaped (backslash, semicolon, comma, newline).
- Lines are folded at 75 octets without splitting UTF-8 characters.
- Single timed events use UTC (``...Z``); recurring timed events use
  ``TZID=<IANA zone>`` so the series follows daylight-saving changes.
- All-day events use ``VALUE=DATE``.
"""
from datetime import timedelta
from datetime import timezone as dt_timezone

from django.conf import settings
from django.http import HttpResponse

from .models import MeetingAttendee
from .recurrence import event_bounds

PRODID = "-//FloLabs//FloBrain Calendar//EN"
PARTSTAT = {
    MeetingAttendee.NEEDS_ACTION: "NEEDS-ACTION",
    MeetingAttendee.ACCEPTED: "ACCEPTED",
    MeetingAttendee.DECLINED: "DECLINED",
    MeetingAttendee.TENTATIVE: "TENTATIVE",
}


def escape_text(value):
    return (
        str(value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def _param(value):
    """A parameter value (e.g. CN): quoted, with characters RFC 5545 forbids removed."""
    cleaned = "".join(ch for ch in str(value or "") if ch not in '"\r\n' and ord(ch) >= 32)
    return f'"{cleaned}"'


def fold(line):
    """Fold a content line to at most 75 octets per physical line."""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    pieces, current, size, limit = [], [], 0, 75
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > limit:
            pieces.append("".join(current))
            current, size, limit = [], 0, 74  # continuation lines start with a space
        current.append(ch)
        size += width
    pieces.append("".join(current))
    return "\r\n ".join(pieces)


def _utc(dt):
    return dt.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _uid(event):
    domain = getattr(settings, "CALENDAR_UID_DOMAIN", "flobrain.app")
    return f"calendar-event-{event.id}@{domain}"


def vevent_lines(event):
    lines = [
        "BEGIN:VEVENT",
        f"UID:{_uid(event)}",
        f"DTSTAMP:{_utc(event.updated_at)}",
        f"SEQUENCE:{event.sequence}",
    ]
    start, end = event_bounds(event, event.date)
    if event.all_day:
        lines.append(f"DTSTART;VALUE=DATE:{event.date.strftime('%Y%m%d')}")
        lines.append(f"DTEND;VALUE=DATE:{(event.date + timedelta(days=1)).strftime('%Y%m%d')}")
    elif event.recurrence:
        tzid = event.timezone or "UTC"
        lines.append(f"DTSTART;TZID={tzid}:{start.strftime('%Y%m%dT%H%M%S')}")
        lines.append(f"DTEND;TZID={tzid}:{end.strftime('%Y%m%dT%H%M%S')}")
    else:
        lines.append(f"DTSTART:{_utc(start)}")
        lines.append(f"DTEND:{_utc(end)}")
    if event.recurrence:
        lines.append(f"RRULE:{event.recurrence}")

    lines.append(f"SUMMARY:{escape_text(event.title)}")
    description = event.description or ""
    if event.join_url:
        joiner = "\n\n" if description else ""
        description = f"{description}{joiner}Join: {event.join_url}"
        if event.conference_passcode:
            description += f"\nPasscode: {event.conference_passcode}"
    if description:
        lines.append(f"DESCRIPTION:{escape_text(description)}")
    if event.location:
        lines.append(f"LOCATION:{escape_text(event.location)}")
    if event.join_url:
        lines.append(f"URL:{event.join_url}")
    lines.append("STATUS:CONFIRMED")

    owner = event.owner
    lines.append(f"ORGANIZER;CN={_param(owner.username or owner.email)}:mailto:{owner.email}")
    for attendee in event.attendees.all():
        if attendee.is_organizer:
            continue
        person = attendee.user
        lines.append(
            "ATTENDEE;"
            f"CN={_param(person.username or person.email)};"
            "ROLE=REQ-PARTICIPANT;"
            f"PARTSTAT={PARTSTAT.get(attendee.response_status, 'NEEDS-ACTION')}:"
            f"mailto:{person.email}"
        )

    for minutes in event.reminders or []:
        lines += [
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{escape_text(event.title)}",
            f"TRIGGER:-PT{int(minutes)}M",
            "END:VALARM",
        ]
    lines.append("END:VEVENT")
    return lines


def build_calendar(events, *, name="FloBrain"):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_text(name)}",
    ]
    for event in events:
        lines.extend(vevent_lines(event))
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


def ics_response(body, filename):
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store"
    return response
