"""
Write ActivityLog rows when tasks, comments, progress updates, time entries
and documents change. Logging must never break the write it describes, so
every receiver swallows (and logs) its own errors.
"""
import logging

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .context import current_user
from .models import ActivityLog

logger = logging.getLogger(__name__)

_ROLE_LABELS = {"lead": "Team Lead", "member": "Member", "intern": "Intern"}


def _name(user):
    if user is None:
        return ""
    return (getattr(user, "username", None) or user.email or "")[:255]


def _team_role(user, team):
    if user is None or team is None:
        return ""
    from teams.models import TeamMember

    role = (
        TeamMember.objects.filter(team=team, user=user)
        .values_list("role", flat=True)
        .first()
    )
    return _ROLE_LABELS.get(role, "")


def _task_team(task):
    board = getattr(task, "board", None)
    return board.team if board is not None and board.team_id else None


def record(activity_type, *, actor, team=None, project=None, target=None,
           details="", started_at=None, ended_at=None, minutes=None):
    try:
        ActivityLog.objects.create(
            actor=actor,
            actor_name=_name(actor),
            actor_role=_team_role(actor, team),
            team=team,
            project=project,
            activity_type=activity_type,
            target_type=target.__class__.__name__.lower() if target is not None else "",
            target_id=str(target.pk) if target is not None else "",
            details=(details or "")[:500],
            started_at=started_at,
            ended_at=ended_at,
            minutes=minutes,
        )
    except Exception:
        logger.exception("Could not write activity log (%s)", activity_type)


# ---------- Tasks ----------

def _connect_task_receivers():
    from tasks.models import Task, TaskComment, TaskProgressUpdate

    @receiver(pre_save, sender=Task, weak=False, dispatch_uid="activity_task_pre_save")
    def remember_task_state(sender, instance, **kwargs):
        if instance.pk is None or kwargs.get("raw"):
            instance._activity_old = None
            return
        instance._activity_old = (
            Task.objects.filter(pk=instance.pk)
            .values("status", "assigned_to_id")
            .first()
        )

    @receiver(post_save, sender=Task, weak=False, dispatch_uid="activity_task_post_save")
    def log_task(sender, instance, created, **kwargs):
        if kwargs.get("raw"):
            return
        try:
            team = _task_team(instance)
            actor = current_user() or (instance.created_by if created else None)
            project = instance.project if instance.project_id else None
            if created:
                record(ActivityLog.TYPE_TASK_CREATED, actor=actor, team=team,
                       project=project, target=instance, details=f"Created task: {instance.title}")
                return
            old = getattr(instance, "_activity_old", None) or {}
            if old.get("status") and old["status"] != instance.status:
                if instance.status == Task.STATUS_DONE:
                    record(ActivityLog.TYPE_TASK_COMPLETED, actor=actor or instance.completed_by,
                           team=team, project=project, target=instance,
                           details=f"Completed task: {instance.title}")
                else:
                    record(ActivityLog.TYPE_TASK_STATUS, actor=actor, team=team, project=project,
                           target=instance,
                           details=f"Moved '{instance.title}' from {old['status']} to {instance.status}")
            if old and old.get("assigned_to_id") != instance.assigned_to_id and instance.assigned_to_id:
                record(ActivityLog.TYPE_TASK_ASSIGNED, actor=actor, team=team, project=project,
                       target=instance,
                       details=f"Assigned '{instance.title}' to {_name(instance.assigned_to)}")
        except Exception:
            logger.exception("Task activity logging failed")

    @receiver(post_save, sender=TaskComment, weak=False, dispatch_uid="activity_comment")
    def log_comment(sender, instance, created, **kwargs):
        if not created or kwargs.get("raw"):
            return
        task = instance.task
        record(ActivityLog.TYPE_COMMENT, actor=instance.author, team=_task_team(task),
               project=task.project if task.project_id else None, target=task,
               details=f"Commented ({instance.kind}) on '{task.title}'")

    @receiver(post_save, sender=TaskProgressUpdate, weak=False, dispatch_uid="activity_progress")
    def log_progress(sender, instance, created, **kwargs):
        if not created or kwargs.get("raw"):
            return
        task = instance.task
        record(ActivityLog.TYPE_PROGRESS, actor=instance.author, team=_task_team(task),
               project=task.project if task.project_id else None, target=task,
               details=f"Posted a progress update on '{task.title}'")


# ---------- Time entries ----------

def _connect_time_receivers():
    from time_tracking.models import TimeEntry

    @receiver(pre_save, sender=TimeEntry, weak=False, dispatch_uid="activity_time_pre_save")
    def remember_time_state(sender, instance, **kwargs):
        if instance.pk is None or kwargs.get("raw"):
            instance._activity_old_status = None
            return
        instance._activity_old_status = (
            TimeEntry.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
        )

    @receiver(post_save, sender=TimeEntry, weak=False, dispatch_uid="activity_time_post_save")
    def log_time(sender, instance, created, **kwargs):
        if kwargs.get("raw") or instance.status != "completed":
            return
        if not created and getattr(instance, "_activity_old_status", None) == "completed":
            return  # an edit of an already-logged entry
        try:
            task = instance.task if instance.task_id else None
            team = _task_team(task) if task else (
                instance.project.team if instance.project_id else None
            )
            project = instance.project if instance.project_id else (
                task.project if task and task.project_id else None
            )
            what = task.title if task else (instance.description or "independent work")
            minutes = round((instance.duration or 0) / 60)
            record(ActivityLog.TYPE_TIME, actor=instance.user, team=team, project=project,
                   target=instance, details=f"Logged {minutes} min on {what}"[:500],
                   started_at=instance.start_time, ended_at=instance.end_time, minutes=minutes)
        except Exception:
            logger.exception("Time activity logging failed")


# ---------- Documents ----------

def _connect_doc_receivers():
    from docs.models import Document, DocumentAttachment

    @receiver(post_save, sender=Document, weak=False, dispatch_uid="activity_doc")
    def log_doc(sender, instance, created, **kwargs):
        if created and not kwargs.get("raw"):
            record(ActivityLog.TYPE_DOC, actor=instance.owner, target=instance,
                   details=f"Created document: {instance.title}")

    @receiver(post_save, sender=DocumentAttachment, weak=False, dispatch_uid="activity_file")
    def log_file(sender, instance, created, **kwargs):
        if created and not kwargs.get("raw"):
            record(ActivityLog.TYPE_FILE, actor=instance.uploaded_by, target=instance,
                   details=f"Uploaded file: {instance.name}")


_connect_task_receivers()
_connect_time_receivers()
_connect_doc_receivers()
