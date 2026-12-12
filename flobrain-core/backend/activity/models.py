from django.db import models


class ActivityLog(models.Model):
    """BE-08: one row per notable action, shown on /leadership/activity.

    Rows are written automatically by activity.signals; nothing in the API
    lets a client create or edit them.
    """

    TYPE_TASK_CREATED = "task_created"
    TYPE_TASK_UPDATED = "task_updated"
    TYPE_TASK_STATUS = "task_status_changed"
    TYPE_TASK_COMPLETED = "task_completed"
    TYPE_TASK_ASSIGNED = "task_assigned"
    TYPE_COMMENT = "comment_added"
    TYPE_PROGRESS = "progress_update"
    TYPE_TIME = "time_logged"
    TYPE_DOC = "doc_created"
    TYPE_FILE = "file_uploaded"

    # Masterclass activity types
    TYPE_MASTERCLASS_ASSIGNED = "masterclass_assigned"
    TYPE_MASTERCLASS_COMPLETED = "masterclass_completed"

    TYPE_CHOICES = [
        (TYPE_TASK_CREATED, "Task created"),
        (TYPE_TASK_UPDATED, "Task updated"),
        (TYPE_TASK_STATUS, "Task status changed"),
        (TYPE_TASK_COMPLETED, "Task completed"),
        (TYPE_TASK_ASSIGNED, "Task assigned"),
        (TYPE_COMMENT, "Comment added"),
        (TYPE_PROGRESS, "Progress update"),
        (TYPE_TIME, "Time logged"),
        (TYPE_DOC, "Document created"),
        (TYPE_FILE, "File uploaded"),
        (TYPE_MASTERCLASS_ASSIGNED, "Masterclass assigned"),
        (TYPE_MASTERCLASS_COMPLETED, "Masterclass completed"),
    ]

    actor = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    # Snapshots, so the log still reads correctly after renames or removals.
    actor_name = models.CharField(max_length=255, blank=True, default="")
    actor_role = models.CharField(max_length=20, blank=True, default="")
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    activity_type = models.CharField(
        max_length=32,
        choices=TYPE_CHOICES,
        db_index=True,
    )
    target_type = models.CharField(max_length=32, blank=True, default="")
    target_id = models.CharField(max_length=64, blank=True, default="")
    details = models.CharField(max_length=500, blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    minutes = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "activity_logs"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["team", "-created_at"]),
            models.Index(fields=["actor", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.activity_type} by {self.actor_name}"