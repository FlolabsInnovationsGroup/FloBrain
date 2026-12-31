from calendar_app.models import MeetingAttendee


def can_access_meeting_chat_room(room, user):
    # Ordinary chat rooms retain their existing permissions.
    if not room.meeting_event_id:
        return True

    event = room.meeting_event

    if event.owner_id == user.id:
        return True

    return MeetingAttendee.objects.filter(
        event_id=room.meeting_event_id,
        user_id=user.id,
    ).exclude(
        response_status=MeetingAttendee.DECLINED,
    ).exists()