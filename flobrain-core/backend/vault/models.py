"""
FloVault: versioned team files with an approval step.

A VaultDocument groups the versions of one logical file. Each VaultFile row
is one version (its own status, uploader, review note and stored bytes).
"""
import uuid

from django.db import models


def vault_upload_path(instance, filename):
    # Random storage name: the original name is kept in ``file_name`` only,
    # so user-controlled names never reach the filesystem.
    return f"vault/{instance.document_id}/{uuid.uuid4().hex}"


class VaultDocument(models.Model):
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, related_name="vault_documents")
    project = models.ForeignKey(
        "projects.Project", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="vault_documents",
    )
    created_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, related_name="vault_documents",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vault_documents"

    def __str__(self):
        return f"VaultDocument {self.pk}"


class VaultFile(models.Model):
    STATUS_WIP = "wip"
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_OUTDATED = "outdated"
    STATUS_CHOICES = [
        (STATUS_WIP, "Work in progress"),
        (STATUS_PENDING, "Pending approval"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_OUTDATED, "Outdated"),
    ]

    document = models.ForeignKey(VaultDocument, on_delete=models.CASCADE, related_name="versions")
    title = models.CharField(max_length=255)
    file_name = models.CharField(max_length=300)
    file_type = models.CharField(max_length=30)
    version = models.CharField(max_length=20)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    file = models.FileField(upload_to=vault_upload_path, max_length=255, blank=True)
    content_type = models.CharField(max_length=120, blank=True, default="")
    size_bytes = models.BigIntegerField(null=True, blank=True)
    link_url = models.URLField(max_length=2048, blank=True, default="")
    uploaded_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, related_name="vault_uploads",
    )
    document_owner = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="vault_owned_files",
    )
    tags = models.JSONField(default=list, blank=True)
    keywords = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True, default="")
    change_note = models.CharField(max_length=500, blank=True, default="")
    review_note = models.TextField(blank=True, null=True)
    reviewed_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="vault_reviews",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    # Lower-cased title, file name, team, project, description, tags and
    # keywords, rebuilt by refresh_search_text(); search filters on it.
    search_text = models.TextField(blank=True, default="", editable=False)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="supersedes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        db_table = "vault_files"
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["document", "version"], name="vault_unique_version_per_document"),
        ]

    def __str__(self):
        return f"{self.title} {self.version}"

    def refresh_search_text(self):
        doc = self.document
        parts = [
            self.title, self.file_name, doc.team.name if doc.team_id else "",
            doc.project.name if doc.project_id else "", self.description,
            " ".join(self.tags or []), " ".join(self.keywords or []),
        ]
        self.search_text = " ".join(p for p in parts if p).lower()


class VaultStar(models.Model):
    user = models.ForeignKey("users.User", on_delete=models.CASCADE, related_name="vault_stars")
    file = models.ForeignKey(VaultFile, on_delete=models.CASCADE, related_name="stars")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vault_stars"
        constraints = [
            models.UniqueConstraint(fields=["user", "file"], name="vault_unique_star"),
        ]
