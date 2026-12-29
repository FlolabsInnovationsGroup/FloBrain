from django.db import models

class CallSession(models.Model):
    STATUS_ACTIVE = "active"
    STATUS_ENDED = "ended"

    room_name = models.CharField(max_length=255, db_index=True)
    chat_room = models.ForeignKey(
        "chat.ChatRoom", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="call_sessions"
    )
    calendar_event = models.ForeignKey(
        "calendar_app.CalendarEvent", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="call_sessions"
    )
    created_by = models.ForeignKey(
        "users.User", null=True, on_delete=models.SET_NULL,
        related_name="call_sessions"
    )
    participants = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=20, default=STATUS_ACTIVE)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    recording_completed = models.BooleanField(default=False)
    recording_id = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.room_name
