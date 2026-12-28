import os
import uuid
from django.utils import timezone

from django.db import models


class Document(models.Model):
    title = models.CharField(max_length=255, default="Untitled Document")
    content = models.TextField(blank=True, default="")
    owner = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="documents",
    )
    is_favorite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "documents"
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


def attachment_upload_path(instance, filename):
    """Random storage name (like chat and vault uploads): never the client's file name,
    so a file's path can't be guessed. ``name`` keeps the display name."""
    ext = os.path.splitext(filename or "")[1].lower()[:10]
    return f"attachments/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{ext}"


class DocumentAttachment(models.Model):
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to=attachment_upload_path, max_length=255)
    extracted_text = models.TextField(blank=True, default="")
    uploaded_by = models.ForeignKey(
        "users.User",
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    is_favorite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "document_attachments"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name