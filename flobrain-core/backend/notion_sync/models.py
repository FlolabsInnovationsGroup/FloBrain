
"""
Read-only mirror of the Notion data FloBrain V2 needs (Floffice workspace):
Teams, Team Members, Tasks and Masterclasses.

Dashboards query these tables instead of calling Notion per request: Notion
allows about 3 requests/second per integration, and a mirror keeps the V2
endpoints fast and available when Notion is slow or down. The mirror is
refreshed by ``notion_sync.sync`` (Celery beat or ``manage.py sync_notion``).

People are matched to FloBrain users by email (case-insensitive).
"""

from django.db import models


class NotionTeam(models.Model):
    notion_id = models.CharField(max_length=36, primary_key=True)
    name = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=50, blank=True, default="")
    masterclass_count = models.PositiveIntegerField(default=0)
    url = models.URLField(max_length=500, blank=True, default="")
    last_edited_time = models.DateTimeField(null=True, blank=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notion_teams"
        ordering = ["name"]

    def __str__(self):
        return self.name or self.notion_id


class NotionMember(models.Model):
    notion_id = models.CharField(max_length=36, primary_key=True)
    name = models.CharField(max_length=255, blank=True, default="")
    email = models.CharField(max_length=254, blank=True, default="", db_index=True)
    personal_email = models.CharField(max_length=254, blank=True, default="", db_index=True)
    role = models.CharField(max_length=50, blank=True, default="", db_index=True)
    status = models.CharField(max_length=50, blank=True, default="")
    time_commitment = models.FloatField(null=True, blank=True)
    # "Total s" rollup: seconds logged in Notion's Time Entries.
    total_seconds = models.FloatField(null=True, blank=True)
    user = models.ForeignKey(
        "users.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notion_members",
    )
    url = models.URLField(max_length=500, blank=True, default="")
    last_edited_time = models.DateTimeField(null=True, blank=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notion_members"
        ordering = ["name"]

    def __str__(self):
        return self.name or self.notion_id


class NotionMemberTeam(models.Model):
    member = models.ForeignKey(
        NotionMember, on_delete=models.CASCADE, related_name="team_links"
    )
    team_notion_id = models.CharField(max_length=36, db_index=True)

    class Meta:
        db_table = "notion_member_teams"
        unique_together = [["member", "team_notion_id"]]


class NotionTask(models.Model):
    STATUS_ARCHIVED = "Archived"
    STATUS_DONE = "Done"
    STATUS_ON_HOLD = "On Hold"
    STATUS_IN_PROGRESS = "In Progress"
    STATUS_NOT_STARTED = "Not Started"

    notion_id = models.CharField(max_length=36, primary_key=True)
    title = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=50, blank=True, default="", db_index=True)
    priority = models.CharField(max_length=50, blank=True, default="")
    description = models.TextField(blank=True, default="")
    due_start = models.DateField(null=True, blank=True, db_index=True)
    due_end = models.DateField(null=True, blank=True, db_index=True)
    done_at = models.DateTimeField(null=True, blank=True, db_index=True)
    blocked_by_count = models.PositiveIntegerField(default=0)
    url = models.URLField(max_length=500, blank=True, default="")
    created_time = models.DateTimeField(null=True, blank=True, db_index=True)
    last_edited_time = models.DateTimeField(null=True, blank=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notion_tasks"
        ordering = ["-created_time"]

    def __str__(self):
        return self.title or self.notion_id

    @property
    def due_date(self):
        return self.due_end or self.due_start


class NotionTaskTeam(models.Model):
    task = models.ForeignKey(
        NotionTask, on_delete=models.CASCADE, related_name="team_links"
    )
    team_notion_id = models.CharField(max_length=36, db_index=True)

    class Meta:
        db_table = "notion_task_teams"
        unique_together = [["task", "team_notion_id"]]


class NotionTaskPerson(models.Model):
    """A person on a Notion task, by email (lower-case)."""

    RELATION_ASSIGNEE = "assignee"
    RELATION_OWNER = "owner"
    RELATION_MEMBER = "member"
    RELATION_CHOICES = [
        (RELATION_ASSIGNEE, "Assignee"),
        (RELATION_OWNER, "Owner"),
        (RELATION_MEMBER, "Team member"),
    ]

    task = models.ForeignKey(
        NotionTask, on_delete=models.CASCADE, related_name="people"
    )
    email = models.CharField(max_length=254, db_index=True)
    relation = models.CharField(max_length=16, choices=RELATION_CHOICES)

    class Meta:
        db_table = "notion_task_people"
        unique_together = [["task", "email", "relation"]]


class NotionSyncState(models.Model):
    """Progress of the sync for one Notion data source."""

    source = models.CharField(max_length=32, primary_key=True)
    last_started_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_full_sync_at = models.DateTimeField(null=True, blank=True)
    # Highest Notion last_edited_time seen; the next incremental sync asks
    # Notion for pages edited since then.
    high_watermark = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    last_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "notion_sync_state"

    def __str__(self):
        return self.source


class NotionMasterclass(models.Model):
    """Read-only mirror of a Masterclass page in the Notion database."""

    notion_id = models.CharField(max_length=36, primary_key=True)
    name = models.CharField(max_length=500, blank=True, default="")
    url = models.URLField(max_length=500, blank=True, default="")
    # Set when the page is trashed/archived in Notion or missing from a full
    # sync. Unlike the other mirrors, masterclass rows are never deleted:
    # MasterclassAssignment rows (user progress) point at them.
    archived = models.BooleanField(default=False, db_index=True)
    last_edited_time = models.DateTimeField(null=True, blank=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notion_masterclasses"
        ordering = ["name"]

    def __str__(self):
        return self.name or self.notion_id


class NotionMasterclassTeam(models.Model):
    """Links a Notion Masterclass page to a Notion team."""

    masterclass = models.ForeignKey(
        NotionMasterclass,
        on_delete=models.CASCADE,
        related_name="team_links",
    )
    team_notion_id = models.CharField(max_length=36, db_index=True)

    class Meta:
        db_table = "notion_masterclass_teams"
        constraints = [
            models.UniqueConstraint(
                fields=["masterclass", "team_notion_id"],
                name="notion_mclass_team_uniq",
            ),
        ]

    def __str__(self):
        return f"{self.masterclass} - {self.team_notion_id}"