
import uuid

from django.db import models


class Board(models.Model):
    BOARD_TYPE_PERSONAL = "personal"
    BOARD_TYPE_TEAM = "team"

    BOARD_TYPE_CHOICES = [
        (BOARD_TYPE_PERSONAL, "Personal"),
        (BOARD_TYPE_TEAM, "Team"),
    ]

    name = models.CharField(max_length=255)
    board_type = models.CharField(
        max_length=16,
        choices=BOARD_TYPE_CHOICES,
    )
    owner = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="owned_boards",
        null=True,
        blank=True,
    )
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.CASCADE,
        related_name="boards",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "boards"

    def __str__(self):
        return self.name


class Task(models.Model):
    STATUS_BACKLOG = "backlog"
    STATUS_TODO = "todo"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_IN_REVIEW = "in_review"
    STATUS_DONE = "done"
    STATUS_BLOCKED = "blocked"

    STATUS_CHOICES = [
        (STATUS_BACKLOG, "Backlog"),
        (STATUS_TODO, "To Do"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_IN_REVIEW, "In Review"),
        (STATUS_DONE, "Done"),
        (STATUS_BLOCKED, "Blocked"),
    ]

    PRIORITY_LOW = "low"
    PRIORITY_MEDIUM = "medium"
    PRIORITY_HIGH = "high"
    PRIORITY_URGENT = "urgent"

    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_URGENT, "Urgent"),
    ]

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_TODO,
        db_index=True,
    )
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default=PRIORITY_MEDIUM,
    )
    board = models.ForeignKey(
        Board,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    created_by = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="created_tasks",
    )
    assigned_to = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
    )
    due_date = models.DateField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    completed_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="completed_tasks",
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # BE-02: a task can belong to a project (on one of the board's teams).
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
    )
    # BE-03: create-task form fields.
    project_manager = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_tasks",
    )
    # Every assignee. ``assigned_to`` stays as the primary assignee so the
    # existing assigned-to-me/assign APIs keep working; it is kept in sync
    # with the first entry of ``assignees``.
    assignees = models.ManyToManyField(
        "users.User",
        blank=True,
        related_name="multi_assigned_tasks",
    )
    # {"objective": str, "context": str, "requirements": [str], "steps": [str],
    #  "deliverables": [str], "acceptance_criteria": [str]} - validated by
    # tasks.serializers.TaskSectionsSerializer.
    sections = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "tasks"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class TaskComment(models.Model):
    KIND_GENERAL = "general"
    KIND_FEEDBACK = "feedback"
    KIND_QUESTION = "question"
    KIND_BLOCKER = "blocker"

    KIND_CHOICES = [
        (KIND_GENERAL, "General"),
        (KIND_FEEDBACK, "Feedback"),
        (KIND_QUESTION, "Question"),
        (KIND_BLOCKER, "Blocker"),
    ]

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="task_comments",
    )
    body = models.TextField()
    # BE-06: which comment panel this belongs to on task detail.
    kind = models.CharField(
        max_length=16,
        choices=KIND_CHOICES,
        default=KIND_GENERAL,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "task_comments"
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment on {self.task.title}"


class TaskResource(models.Model):
    """BE-04: a link attached to a task ("Related Resources" panel)."""

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="resources",
    )
    title = models.CharField(max_length=255)
    url = models.URLField(max_length=2048)
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="task_resources",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "task_resources"
        ordering = ["created_at", "id"]

    def __str__(self):
        return self.title


class TaskProgressUpdate(models.Model):
    """BE-05: a progress note on a task ("Progress Updates / WIP" panel)."""

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="progress_updates",
    )
    author = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="task_progress_updates",
    )
    progress = models.TextField()
    next_steps = models.TextField(blank=True, default="")
    percent_complete = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "task_progress_updates"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(percent_complete__isnull=True)
                | models.Q(percent_complete__lte=100),
                name="task_update_percent_0_100",
            ),
        ]

    def __str__(self):
        return f"Update on {self.task_id}"


def _task_update_upload_to(instance, filename):
    # Random storage name: the client's filename is kept only as metadata,
    # so it can't be used for path traversal or to guess other files.
    return f"task_updates/{instance.update.task_id}/{uuid.uuid4().hex}"


class TaskUpdateAttachment(models.Model):
    """A file on a progress update. Served only through the authenticated
    download endpoint, never through /media/ links."""

    update = models.ForeignKey(
        TaskProgressUpdate,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(upload_to=_task_update_upload_to, max_length=255)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "task_update_attachments"
        ordering = ["id"]

    def __str__(self):
        return self.original_name


def _task_submission_upload_to(instance, filename):
    """Random storage name; the original name is kept in original_name."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"task_submissions/{instance.submission.task_id}/{uuid.uuid4().hex}.{ext}"


class TaskSubmission(models.Model):
    """
    One version of an assignee's deliverable for review (intern task
    details page). The newest non-draft version drives the workflow:

      none / draft only      -> in_progress
      submitted              -> in_review
      changes_requested      -> changes_requested
      approved               -> approved
    """

    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_CHANGES_REQUESTED = "changes_requested"
    STATUS_APPROVED = "approved"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_CHANGES_REQUESTED, "Changes requested"),
        (STATUS_APPROVED, "Approved"),
    ]

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="submissions")
    submitted_by = models.ForeignKey(
        "users.User", on_delete=models.CASCADE, related_name="task_submissions"
    )
    # 0 for a draft that was never submitted; versions count from 1.
    version = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    deliverable_url = models.URLField(max_length=2000, blank=True, default="")
    deliverable_title = models.CharField(max_length=255, blank=True, default="")
    deliverable_kind = models.CharField(max_length=100, blank=True, default="")
    note = models.TextField(blank=True, default="")
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_message = models.TextField(blank=True, default="")
    requested_changes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "task_submissions"
        ordering = ["-version", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["task", "submitted_by"],
                condition=models.Q(status="draft"),
                name="one_draft_per_task_and_user",
            ),
        ]


class TaskSubmissionFile(models.Model):
    submission = models.ForeignKey(TaskSubmission, on_delete=models.CASCADE, related_name="files")
    file = models.FileField(upload_to=_task_submission_upload_to, max_length=255)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "task_submission_files"
        ordering = ["id"]


class TaskIdea(models.Model):
    """Brainwriting panel on the task detail page."""

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="ideas")
    author = models.ForeignKey("users.User", on_delete=models.CASCADE, related_name="task_ideas")
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "task_ideas"
        ordering = ["created_at", "id"]
