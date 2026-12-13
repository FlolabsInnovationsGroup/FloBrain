"""
Deliverable review workflow (intern task details page) and Brainwriting.

  GET    /api/tasks/{id}/submission/                  workflow state + current/previous version
  POST   /api/tasks/{id}/submission/                  submit or resubmit (assignees). JSON or multipart:
         deliverable_url (required), note (required), deliverable_title?, deliverable_kind?, files[]?
         While in review this edits the pending version instead of creating a new one.
  PUT    /api/tasks/{id}/submission/draft/            save the caller's draft (same fields, all optional)
  POST   /api/tasks/{id}/submission/review/           reviewer decision:
         {decision: approved|changes_requested, message, requested_changes: [..]}
  GET    /api/tasks/{id}/submission/files/{file_id}/  authenticated download

  GET    /api/tasks/{id}/ideas/                       Brainwriting ideas
  POST   /api/tasks/{id}/ideas/                       {body}
  DELETE /api/tasks/{id}/ideas/{idea_id}/             author, task creator or team lead

Reviewers: the task's project manager, a lead of the task's team, the task
creator, or an admin; never the person who submitted the version.
Approval marks the task done (credited to the submitter); a change request
moves it back to in progress; submitting moves it to in review.
"""
import os
import re

from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from flobrain.api_support import V2UploadThrottle, V2WriteThrottle, authenticate, unauthorized
from flobrain.sanitize import PlainTextField, PlainTextListField, clean_text, validate_safe_url
from teams.models import TeamMember

from .collab_views import _can_delete, _validate_upload
from .models import Board, Task, TaskIdea, TaskSubmission, TaskSubmissionFile
from .serializers import user_ref
from .views import accessible_tasks_for, track_completion

WORKFLOW_BY_STATUS = {
    TaskSubmission.STATUS_SUBMITTED: "in_review",
    TaskSubmission.STATUS_CHANGES_REQUESTED: "changes_requested",
    TaskSubmission.STATUS_APPROVED: "approved",
}
MAX_IDEAS = 200
BARE_DOMAIN = re.compile(r"^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(:\d{1,5})?([/?#]\S*)?$")


# ---------------- helpers ----------------

def _task_or_404(user, task_id):
    return get_object_or_404(accessible_tasks_for(user).select_related("board__team"), id=task_id)


def _is_admin(user):
    return user.roles.filter(name="admin").exists()


def _is_assignee(user, task):
    return task.assigned_to_id == user.id or task.assignees.filter(id=user.id).exists()


def _team_lead(task):
    if task.board.board_type != Board.BOARD_TYPE_TEAM:
        return None
    member = (
        TeamMember.objects.filter(team_id=task.board.team_id, role="lead")
        .select_related("user").order_by("joined_at").first()
    )
    return member.user if member else None


def _reviewer(task):
    """Who the intern page names as reviewer."""
    return task.project_manager or _team_lead(task) or task.created_by


def _can_review(user, task, submission=None):
    if submission is not None and submission.submitted_by_id == user.id:
        return False
    if _is_admin(user) or task.project_manager_id == user.id or task.created_by_id == user.id:
        return True
    return task.board.board_type == Board.BOARD_TYPE_TEAM and TeamMember.objects.filter(
        team_id=task.board.team_id, user=user, role="lead"
    ).exists()


def _latest(task):
    return (
        task.submissions.exclude(status=TaskSubmission.STATUS_DRAFT)
        .select_related("submitted_by", "reviewed_by").prefetch_related("files")
        .order_by("-version", "-id").first()
    )


def _human_size(size):
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size} B"  # pragma: no cover


def _file_data(f, task_id):
    return {
        "id": f.id,
        "name": f.original_name,
        "size": _human_size(f.size),
        "size_bytes": f.size,
        "content_type": f.content_type,
        "download_url": f"/api/tasks/{task_id}/submission/files/{f.id}/",
    }


def _version_data(sub):
    if sub is None:
        return None
    review = None
    if sub.reviewed_at:
        review = {
            "decision": "approved" if sub.status == TaskSubmission.STATUS_APPROVED else "changes_requested",
            "reviewer": user_ref(sub.reviewed_by),
            "reviewed_at": sub.reviewed_at,
            "message": sub.review_message,
            "requested_changes": sub.requested_changes,
        }
    return {
        "id": sub.id,
        "version": sub.version,
        "status": sub.status,
        "submitted_by": user_ref(sub.submitted_by),
        "submitted_at": sub.submitted_at,
        "deliverable_url": sub.deliverable_url,
        "deliverable_title": sub.deliverable_title,
        "deliverable_kind": sub.deliverable_kind,
        "note": sub.note,
        "files": [_file_data(f, sub.task_id) for f in sub.files.all()],
        "review": review,
    }


def submission_state(task, user):
    """The payload of GET /submission/ (also embedded in the task detail)."""
    history = list(
        task.submissions.exclude(status=TaskSubmission.STATUS_DRAFT)
        .select_related("submitted_by", "reviewed_by").prefetch_related("files")
        .order_by("-version", "-id")
    )
    current = history[0] if history else None
    workflow = WORKFLOW_BY_STATUS.get(current.status, "in_progress") if current else "in_progress"
    draft = (
        task.submissions.filter(status=TaskSubmission.STATUS_DRAFT, submitted_by=user)
        .prefetch_related("files").first()
    )
    return {
        "workflow_status": workflow,
        "version": current.version if current else 0,
        "reviewer": user_ref(_reviewer(task)),
        "current": _version_data(current),
        "previous": _version_data(history[1]) if len(history) > 1 else None,
        "history": [_version_data(s) for s in history],
        "draft": _version_data(draft),
        "can_submit": _is_assignee(user, task) and workflow != "approved",
        "can_review": workflow == "in_review" and _can_review(user, task, current),
    }


class DeliverableUrlField(serializers.CharField):
    """A link to the deliverable. Bare domains get https:// added; only http(s) is accepted."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 2000)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        value = super().to_internal_value(data).strip()
        if not value:
            return value
        if "://" not in value:
            # Only a bare domain ("notion.so/page") gets https:// added, so a
            # scheme like "javascript:" can't be smuggled in as a host.
            if not BARE_DOMAIN.match(value):
                raise serializers.ValidationError("Enter a valid http(s) link.")
            value = f"https://{value}"
        try:
            validate_safe_url(value)
        except Exception:
            raise serializers.ValidationError("Enter a valid http(s) link.")
        return value


class SubmissionInputSerializer(serializers.Serializer):
    deliverable_url = DeliverableUrlField()
    note = PlainTextField(max_length=5000)
    deliverable_title = PlainTextField(max_length=255, multiline=False, required=False, allow_blank=True)
    deliverable_kind = PlainTextField(max_length=100, multiline=False, required=False, allow_blank=True)


class DraftInputSerializer(SubmissionInputSerializer):
    deliverable_url = DeliverableUrlField(required=False, allow_blank=True)
    note = PlainTextField(max_length=5000, required=False, allow_blank=True)


class ReviewInputSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approved", "changes_requested"])
    message = PlainTextField(max_length=5000, required=False, allow_blank=True, default="")
    requested_changes = PlainTextListField(item_max_length=500, max_items=20, required=False, default=list)

    def validate(self, attrs):
        if attrs["decision"] == "changes_requested" and not (attrs["message"] or attrs["requested_changes"]):
            raise serializers.ValidationError(
                {"message": ["Say what needs to change (a message or at least one requested change)."]}
            )
        return attrs


def _uploads(request):
    files = request.FILES.getlist("files") if hasattr(request, "FILES") else []
    if len(files) > settings.TASK_UPDATE_MAX_FILES:
        raise serializers.ValidationError(
            {"files": [f"At most {settings.TASK_UPDATE_MAX_FILES} files."]}
        )
    checked = []
    for upload in files:
        try:
            checked.append((upload,) + _validate_upload(upload))
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"files": exc.detail})
    return checked


def _store_files(submission, checked):
    for upload, ext, content_type in checked:
        original = clean_text(os.path.basename(upload.name), multiline=False)[:200] or f"file.{ext}"
        TaskSubmissionFile.objects.create(
            submission=submission, file=upload, original_name=original,
            content_type=content_type, size=upload.size,
        )


def _delete_files_on_commit(submission):
    stored = [f.file for f in submission.files.all()]
    submission.files.all().delete()
    transaction.on_commit(lambda: [f.delete(save=False) for f in stored])


def _input(request):
    """Request body as a plain dict (multipart QueryDicts carry files separately)."""
    data = request.data
    if hasattr(data, "dict"):
        data = data.dict()
        data.pop("files", None)
    return data


def _record(activity_type, user, task, details):
    try:
        from activity.signals import record

        record(activity_type, actor=user, team=task.board.team if task.board.team_id else None,
               project=task.project, target=task, details=details)
    except Exception:  # pragma: no cover - logging must never break the request
        pass


# ---------------- submission ----------------

@api_view(["GET", "POST"])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@throttle_classes([V2UploadThrottle])
def task_submission(request, task_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)

    if request.method == "GET":
        return Response(submission_state(task, user))

    if not _is_assignee(user, task):
        return Response({"detail": "Only people assigned to this task can submit it."},
                        status=status.HTTP_403_FORBIDDEN)
    serializer = SubmissionInputSerializer(data=_input(request))
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        checked = _uploads(request)
    except serializers.ValidationError as exc:
        return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        task = Task.objects.select_for_update().get(id=task.id)
        current = _latest(task)
        if current and current.status == TaskSubmission.STATUS_APPROVED:
            return Response({"detail": "This task's deliverable is already approved."},
                            status=status.HTTP_409_CONFLICT)

        now = timezone.now()
        fields = serializer.validated_data
        if current and current.status == TaskSubmission.STATUS_SUBMITTED:
            # Editing the version that is waiting for review.
            if current.submitted_by_id != user.id:
                return Response({"detail": "Another assignee's version is waiting for review."},
                                status=status.HTTP_409_CONFLICT)
            submission = current
            for key, value in fields.items():
                setattr(submission, key, value)
            submission.submitted_at = now
            submission.save()
            if checked:
                _delete_files_on_commit(submission)
        else:
            draft = task.submissions.filter(status=TaskSubmission.STATUS_DRAFT, submitted_by=user).first()
            submission = draft or TaskSubmission(task=task, submitted_by=user)
            for key, value in fields.items():
                setattr(submission, key, value)
            submission.version = (current.version if current else 0) + 1
            submission.status = TaskSubmission.STATUS_SUBMITTED
            submission.submitted_at = now
            submission.save()
            if checked and draft:
                _delete_files_on_commit(submission)
        _store_files(submission, checked)

        old_status = task.status
        if task.status != Task.STATUS_IN_REVIEW:
            task.status = Task.STATUS_IN_REVIEW
            task.save(update_fields=["status", "updated_at"])
            track_completion(task, old_status, user)

    _record("progress_update", user, task, f"Submitted v{submission.version} for review: {task.title}")
    return Response(submission_state(task, user), status=status.HTTP_201_CREATED)


@api_view(["PUT"])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@throttle_classes([V2UploadThrottle])
def task_submission_draft(request, task_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    if not _is_assignee(user, task):
        return Response({"detail": "Only people assigned to this task can save a draft."},
                        status=status.HTTP_403_FORBIDDEN)
    serializer = DraftInputSerializer(data=_input(request))
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        checked = _uploads(request)
    except serializers.ValidationError as exc:
        return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        draft, _ = TaskSubmission.objects.get_or_create(
            task=task, submitted_by=user, status=TaskSubmission.STATUS_DRAFT
        )
        for key, value in serializer.validated_data.items():
            setattr(draft, key, value)
        draft.save()
        if checked:
            _delete_files_on_commit(draft)
            _store_files(draft, checked)
    return Response(_version_data(draft))


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def task_submission_review(request, task_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    serializer = ReviewInputSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        task = Task.objects.select_for_update().select_related("board").get(id=task.id)
        current = _latest(task)
        if current is None or current.status != TaskSubmission.STATUS_SUBMITTED:
            return Response({"detail": "There is no version waiting for review."},
                            status=status.HTTP_409_CONFLICT)
        if not _can_review(user, task, current):
            return Response({"detail": "You can't review this submission."},
                            status=status.HTTP_403_FORBIDDEN)

        data = serializer.validated_data
        approved = data["decision"] == "approved"
        current.status = TaskSubmission.STATUS_APPROVED if approved else TaskSubmission.STATUS_CHANGES_REQUESTED
        current.reviewed_by = user
        current.reviewed_at = timezone.now()
        current.review_message = data["message"]
        current.requested_changes = data["requested_changes"]
        current.save()

        old_status = task.status
        task.status = Task.STATUS_DONE if approved else Task.STATUS_IN_PROGRESS
        task.save(update_fields=["status", "updated_at"])
        # Completion is credited to the person whose work was approved.
        track_completion(task, old_status, current.submitted_by)

    verb = "Approved" if approved else "Requested changes on"
    _record("task_updated", user, task, f"{verb} v{current.version}: {task.title}")
    return Response(submission_state(task, user))


@api_view(["GET"])
def task_submission_file(request, task_id, file_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    stored = get_object_or_404(TaskSubmissionFile, id=file_id, submission__task=task)
    # Drafts are private to their author.
    if stored.submission.status == TaskSubmission.STATUS_DRAFT and stored.submission.submitted_by_id != user.id:
        return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
    try:
        handle = stored.file.open("rb")
    except FileNotFoundError:
        return Response({"detail": "File not found."}, status=status.HTTP_404_NOT_FOUND)
    response = FileResponse(handle, as_attachment=True, filename=stored.original_name,
                            content_type=stored.content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response


# ---------------- Brainwriting ----------------

class IdeaInputSerializer(serializers.Serializer):
    body = PlainTextField(max_length=2000)


def _idea_data(idea):
    return {"id": idea.id, "body": idea.body, "author": user_ref(idea.author), "created_at": idea.created_at}


@api_view(["GET", "POST"])
@throttle_classes([V2WriteThrottle])
def task_ideas(request, task_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    if request.method == "GET":
        return Response([_idea_data(i) for i in task.ideas.select_related("author")])
    if task.ideas.count() >= MAX_IDEAS:
        return Response({"detail": f"A task can have at most {MAX_IDEAS} ideas."},
                        status=status.HTTP_400_BAD_REQUEST)
    serializer = IdeaInputSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    idea = TaskIdea.objects.create(task=task, author=user, body=serializer.validated_data["body"])
    return Response(_idea_data(idea), status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@throttle_classes([V2WriteThrottle])
def task_idea_detail(request, task_id, idea_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    task = _task_or_404(user, task_id)
    idea = get_object_or_404(TaskIdea, id=idea_id, task=task)
    if not _can_delete(user, task, idea.author_id):
        return Response({"detail": "Only the author, the task creator or a team lead can remove it."},
                        status=status.HTTP_403_FORBIDDEN)
    idea.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)
