"""
Task collaboration panels on the V2 task detail page.

BE-04  Related Resources
  GET    /api/tasks/{task_id}/resources/
  POST   /api/tasks/{task_id}/resources/                {title, url, notes?}
  DELETE /api/tasks/{task_id}/resources/{resource_id}/

BE-05  Progress Updates / WIP
  GET    /api/tasks/{task_id}/updates/
  POST   /api/tasks/{task_id}/updates/                  JSON or multipart:
         progress (required), next_steps?, percent_complete? (0-100),
         files[] (multipart only, up to TASK_UPDATE_MAX_FILES)
  DELETE /api/tasks/{task_id}/updates/{update_id}/
  GET    /api/tasks/{task_id}/updates/{update_id}/files/{file_id}/  (download)

Access: anyone who can see the task (tasks.views.accessible_tasks_for);
otherwise 404, so task ids don't leak. Deleting: the author, the task
creator, or a lead of the task's team.
"""
import os

from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from flobrain.api_support import V2UploadThrottle, V2WriteThrottle, authenticate, unauthorized
from flobrain.sanitize import PlainTextField, SafeURLField, clean_text
from teams.models import TeamMember

from .models import Board, TaskProgressUpdate, TaskResource, TaskUpdateAttachment
from .serializers import user_ref
from .views import accessible_tasks_for

# Extension -> (content type we serve it as, magic-byte check).
ALLOWED_UPLOADS = {
    "pdf": ("application/pdf", lambda head: head.startswith(b"%PDF-")),
    "png": ("image/png", lambda head: head.startswith(b"\x89PNG\r\n\x1a\n")),
    "jpg": ("image/jpeg", lambda head: head.startswith(b"\xff\xd8\xff")),
    "jpeg": ("image/jpeg", lambda head: head.startswith(b"\xff\xd8\xff")),
    "gif": ("image/gif", lambda head: head[:6] in (b"GIF87a", b"GIF89a")),
    "webp": ("image/webp", lambda head: head[:4] == b"RIFF" and head[8:12] == b"WEBP"),
    "docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        lambda head: head.startswith(b"PK\x03\x04"),
    ),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        lambda head: head.startswith(b"PK\x03\x04"),
    ),
    "pptx": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        lambda head: head.startswith(b"PK\x03\x04"),
    ),
    "txt": ("text/plain", None),
    "md": ("text/plain", None),
    "csv": ("text/csv", None),
}


def _task_or_404(user, task_id):
    return get_object_or_404(accessible_tasks_for(user), id=task_id)


def _is_team_lead(user, task):
    board = task.board
    return board.board_type == Board.BOARD_TYPE_TEAM and TeamMember.objects.filter(
        team_id=board.team_id, user=user, role="lead"
    ).exists()


def _can_delete(user, task, owner_id):
    return owner_id == user.id or task.created_by_id == user.id or _is_team_lead(user, task)


# ---------------- BE-04: resources ----------------

class ResourceInputSerializer(serializers.Serializer):
    title = PlainTextField(max_length=255, multiline=False)
    url = SafeURLField()
    notes = PlainTextField(max_length=2000, required=False, allow_blank=True, default="")


def _resource_data(resource):
    return {
        "id": resource.id,
        "title": resource.title,
        "url": resource.url,
        "notes": resource.notes,
        "created_by": user_ref(resource.created_by),
        "created_at": resource.created_at,
    }


@api_view(["GET", "POST"])
@throttle_classes([V2WriteThrottle])
def task_resources(request, task_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)

    if request.method == "GET":
        resources = task.resources.select_related("created_by")
        return Response([_resource_data(r) for r in resources])

    if task.resources.count() >= 100:
        return Response(
            {"detail": "A task can have at most 100 resources."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    serializer = ResourceInputSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    resource = TaskResource.objects.create(task=task, created_by=user, **serializer.validated_data)
    return Response(_resource_data(resource), status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@throttle_classes([V2WriteThrottle])
def task_resource_detail(request, task_id, resource_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    resource = get_object_or_404(TaskResource, id=resource_id, task=task)
    if not _can_delete(user, task, resource.created_by_id):
        return Response(
            {"detail": "Only the person who added it, the task creator or a team lead can remove it."},
            status=status.HTTP_403_FORBIDDEN,
        )
    resource.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------- BE-05: progress updates ----------------

class ProgressUpdateInputSerializer(serializers.Serializer):
    progress = PlainTextField(max_length=5000)
    next_steps = PlainTextField(max_length=5000, required=False, allow_blank=True, default="")
    percent_complete = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=100, default=None
    )


def _validate_upload(upload, max_bytes=None):
    """Return (extension, content_type) or raise ValidationError.

    ``max_bytes`` defaults to TASK_UPDATE_FILE_MAX_BYTES; other features
    (chat attachments) pass their own cap.
    """
    if max_bytes is None:
        max_bytes = settings.TASK_UPDATE_FILE_MAX_BYTES
    name = os.path.basename(upload.name or "")
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_UPLOADS:
        raise serializers.ValidationError(
            f"'{clean_text(name)[:100]}': file type not allowed. Allowed: "
            f"{', '.join(sorted(ALLOWED_UPLOADS))}."
        )
    if upload.size > max_bytes:
        raise serializers.ValidationError(
            f"'{clean_text(name)[:100]}' is larger than "
            f"{max_bytes // (1024 * 1024)} MB."
        )
    if upload.size == 0:
        raise serializers.ValidationError(f"'{clean_text(name)[:100]}' is empty.")
    content_type, check = ALLOWED_UPLOADS[ext]
    upload.seek(0)
    head = upload.read(16)
    upload.seek(0)
    if check is not None:
        if not check(head):
            raise serializers.ValidationError(
                f"'{clean_text(name)[:100]}' does not look like a .{ext} file."
            )
    else:
        sample = upload.read(64 * 1024)
        upload.seek(0)
        if b"\x00" in sample:
            raise serializers.ValidationError(f"'{clean_text(name)[:100]}' is not a text file.")
        try:
            sample.decode("utf-8")
        except UnicodeDecodeError as exc:
            # A multi-byte character cut at the sample boundary is fine.
            if exc.start < len(sample) - 4:
                raise serializers.ValidationError(
                    f"'{clean_text(name)[:100]}' is not UTF-8 text."
                )
    return ext, content_type


def _update_data(update, task_id):
    return {
        "id": update.id,
        "author": user_ref(update.author),
        "progress": update.progress,
        "next_steps": update.next_steps,
        "percent_complete": update.percent_complete,
        "files": [
            {
                "id": a.id,
                "name": a.original_name,
                "content_type": a.content_type,
                "size": a.size,
                "download_url": f"/api/tasks/{task_id}/updates/{update.id}/files/{a.id}/",
            }
            for a in update.attachments.all()
        ],
        "created_at": update.created_at,
    }


@api_view(["GET", "POST"])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@throttle_classes([V2UploadThrottle])
def task_updates(request, task_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)

    if request.method == "GET":
        updates = task.progress_updates.select_related("author").prefetch_related("attachments")
        return Response([_update_data(u, task.id) for u in updates])

    serializer = ProgressUpdateInputSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    files = request.FILES.getlist("files") if hasattr(request, "FILES") else []
    if len(files) > settings.TASK_UPDATE_MAX_FILES:
        return Response(
            {"files": [f"At most {settings.TASK_UPDATE_MAX_FILES} files per update."]},
            status=status.HTTP_400_BAD_REQUEST,
        )
    checked = []
    for upload in files:
        try:
            checked.append((upload,) + _validate_upload(upload))
        except serializers.ValidationError as exc:
            return Response({"files": exc.detail}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        update = TaskProgressUpdate.objects.create(task=task, author=user, **serializer.validated_data)
        for upload, ext, content_type in checked:
            original = clean_text(os.path.basename(upload.name), multiline=False)[:200] or f"file.{ext}"
            TaskUpdateAttachment.objects.create(
                update=update,
                file=upload,
                original_name=original,
                content_type=content_type,
                size=upload.size,
            )
    return Response(_update_data(update, task.id), status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@throttle_classes([V2WriteThrottle])
def task_update_detail(request, task_id, update_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    update = get_object_or_404(TaskProgressUpdate, id=update_id, task=task)
    if not _can_delete(user, task, update.author_id):
        return Response(
            {"detail": "Only the author, the task creator or a team lead can delete this update."},
            status=status.HTTP_403_FORBIDDEN,
        )
    with transaction.atomic():
        files = [a.file for a in update.attachments.all()]
        update.delete()
        for stored in files:
            transaction.on_commit(lambda f=stored: f.delete(save=False))
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
def task_update_file(request, task_id, update_id, file_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    attachment = get_object_or_404(
        TaskUpdateAttachment, id=file_id, update_id=update_id, update__task=task
    )
    try:
        handle = attachment.file.open("rb")
    except FileNotFoundError:
        return Response({"detail": "File not found."}, status=status.HTTP_404_NOT_FOUND)
    response = FileResponse(
        handle,
        as_attachment=True,
        filename=attachment.original_name,
        content_type=attachment.content_type,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response
