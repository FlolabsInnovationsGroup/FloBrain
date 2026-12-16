import uuid

from django.db import models
from django.utils import timezone


class WebChatChannel(models.Model):
    """
    A website chat channel that lets an external site (e.g. Space Buddy) talk
    to FloBrain's AI without requiring a user account.

    The site_key acts as the channel's public identifier and is included in
    the endpoint URL.  allowed_origins lists every origin permitted to call the
    endpoint; requests from other origins are rejected with 403.
    """

    site_key = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        db_index=True,
        editable=False,
    )
    name = models.CharField(max_length=255)
    allowed_origins = models.JSONField(
        default=list,
        help_text="JSON array of allowed origins, e.g. [\"https://spacebuddy.example.com\"]",
    )
    system_prompt = models.TextField(
        blank=True,
        help_text="Custom system prompt sent to the AI for this channel. "
                  "Leave blank to use the default.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "webchat_channels"
        ordering = ["name"]

    def __str__(self):
        return self.name
