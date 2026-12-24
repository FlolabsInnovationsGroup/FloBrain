"""
Project payloads for /leadership/projects, /leadership/projects/{id} and
/leadership/projects/new.

`status` is always the raw value (on_track | at_risk | completed); the
frontend maps it to its own labels. `status_label` carries the English label.
"""
from django.utils import timezone
from rest_framework import serializers

from flobrain.sanitize import PlainTextField
from teams.models import TeamMember

from .models import Project, ProjectGoal, ProjectMilestone

MAX_MEMBERS = 100
MAX_GOALS = 50
MAX_MILESTONES = 50


def _display_name(user):
    if user is None:
        return ""
    return user.username or user.email


def person(user):
    return {"id": str(user.id), "name": _display_name(user)} if user else None


def project_progress(project):
    """
    Progress shown on cards: the average of milestone progress when the
    project has milestones, else the share of its tasks that are done, else
    the stored value.
    """
    milestones = list(project.milestones.all())
    if milestones:
        return round(sum(m.progress for m in milestones) / len(milestones))
    from tasks.models import Task

    total = project.tasks.count()
    if total:
        return round(project.tasks.filter(status=Task.STATUS_DONE).count() * 100 / total)
    return project.progress


def intern_count(project):
    interns = TeamMember.objects.filter(team_id=project.team_id, role="intern")
    member_ids = list(project.members.values_list("id", flat=True))
    if member_ids:
        interns = interns.filter(user_id__in=member_ids)
    return interns.count()


def timeline(milestones):
    """Dated milestones in date order: done, then one current, then upcoming."""
    dated = sorted((m for m in milestones if m.target_date), key=lambda m: (m.target_date, m.position, m.id))
    stages, current_given = [], False
    for m in dated:
        if m.progress >= 100:
            state = "done"
        elif not current_given:
            state, current_given = "current", True
        else:
            state = "upcoming"
        stages.append({"id": m.id, "label": m.label, "date": m.target_date.isoformat(), "state": state})
    return stages


def goal_data(goal):
    return {"id": goal.id, "label": goal.label, "done": goal.done}


def milestone_data(milestone):
    return {
        "id": milestone.id,
        "label": milestone.label,
        "progress": milestone.progress,
        "target_date": milestone.target_date.isoformat() if milestone.target_date else None,
    }


def project_row(project):
    """One row of GET /api/projects/ (and the base of the detail payload)."""
    active_tasks = getattr(project, "active_tasks", None)
    closed_tasks = getattr(project, "closed_tasks", None)
    if active_tasks is None or closed_tasks is None:
        from tasks.models import Task

        active_tasks = project.tasks.exclude(status=Task.STATUS_DONE).count()
        closed_tasks = project.tasks.filter(status=Task.STATUS_DONE).count()
    return {
        "id": project.id,
        "name": project.name,
        "team": project.team.name,
        "team_id": project.team_id,
        "team_lead": _display_name(project.team_lead),
        "team_lead_id": str(project.team_lead_id) if project.team_lead_id else None,
        "interns": intern_count(project),
        "progress": project_progress(project),
        "status": project.status,
        "status_label": project.get_status_display(),
        "priority": project.priority,
        "description": project.description,
        "members": [person(member) for member in project.members.all()],
        "active_tasks": active_tasks,
        "closed_tasks": closed_tasks,
        "target_date": project.target_date.isoformat() if project.target_date else None,
    }


def project_detail(project, *, can_edit, can_delete=False):
    from tasks.models import Task

    milestones = list(project.milestones.all())
    data = project_row(project)
    data.update({
        "description": project.description,
        "project_type": project.project_type,
        "tasks": project.tasks.count(),
        "open_tasks": project.tasks.exclude(status=Task.STATUS_DONE).count(),
        "done_tasks": project.tasks.filter(status=Task.STATUS_DONE).count(),
        "goals": [goal_data(g) for g in project.goals.all()],
        "milestones": [milestone_data(m) for m in milestones],
        "timeline": timeline(milestones),
        "created_by": person(project.created_by),
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "can_edit": can_edit,
        # Deleting needs a lead of the project's team or an admin; the
        # project lead alone may edit but not delete.
        "can_delete": can_delete,
    })
    return data


class TeamProjectSerializer(serializers.ModelSerializer):
    """
    Compact serializer used inside TeamDetailSerializer.projects[].
    Matches the frontend TeamProject interface:
      { id, name, activeTasks, closedTasks, activeInterns, progress }
    Task counts come from Task.project (BE-02).
    """
    active_tasks = serializers.SerializerMethodField()
    closed_tasks = serializers.SerializerMethodField()
    active_interns = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()

    def get_active_tasks(self, obj):
        from tasks.models import Task

        return obj.tasks.exclude(status=Task.STATUS_DONE).count()

    def get_closed_tasks(self, obj):
        from tasks.models import Task

        return obj.tasks.filter(status=Task.STATUS_DONE).count()

    def get_active_interns(self, obj):
        return intern_count(obj)

    def get_progress(self, obj):
        return project_progress(obj)

    class Meta:
        model = Project
        fields = [
            "id", "name", "active_tasks", "closed_tasks",
            "active_interns", "progress",
        ]
        read_only_fields = fields


class ProjectWriteSerializer(serializers.Serializer):
    """
    POST /api/projects/ and PATCH /api/projects/{id}/.

    The team can only be set on create. People must be members of the
    project's team. Unknown keys are rejected.
    """

    name = PlainTextField(max_length=255, multiline=False)
    team_id = serializers.IntegerField(min_value=1)
    team_lead_id = serializers.UUIDField(required=False, allow_null=True)
    description = PlainTextField(max_length=1000, required=False, allow_blank=True)
    project_type = PlainTextField(max_length=100, multiline=False, required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=[c[0] for c in Project.PRIORITY_CHOICES], required=False)
    status = serializers.ChoiceField(choices=[c[0] for c in Project.STATUS_CHOICES], required=False)
    progress = serializers.IntegerField(min_value=0, max_value=100, required=False)
    target_date = serializers.DateField(required=False, allow_null=True)
    member_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, max_length=MAX_MEMBERS
    )

    def __init__(self, *args, team=None, **kwargs):
        # On create the team comes from team_id (checked by the view); on
        # update it is the project's team and cannot change.
        self.team = team
        super().__init__(*args, **kwargs)
        if self.instance is not None:
            self.fields.pop("team_id")

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unknown = set(data.keys()) - set(self.fields)
            if unknown:
                raise serializers.ValidationError(
                    {key: ["Unknown field."] for key in sorted(unknown)}
                )
        return super().to_internal_value(data)

    def validate_target_date(self, value):
        # A new project can't be due in the past; an existing one may already be overdue.
        if value and self.instance is None and value < timezone.localdate():
            raise serializers.ValidationError("Target date can't be in the past.")
        return value

    def _team_member_ids(self):
        return set(TeamMember.objects.filter(team=self.team).values_list("user_id", flat=True))

    def validate(self, attrs):
        if self.team is None:
            return attrs
        members = self._team_member_ids()
        lead_id = attrs.get("team_lead_id")
        if lead_id and lead_id not in members:
            raise serializers.ValidationError({"team_lead_id": ["Must be a member of the project's team."]})
        member_ids = attrs.get("member_ids")
        if member_ids:
            outside = [str(m) for m in dict.fromkeys(member_ids) if m not in members]
            if outside:
                raise serializers.ValidationError(
                    {"member_ids": [f"Not members of the project's team: {', '.join(outside)}."]}
                )
        return attrs

    def save_project(self, *, user):
        from users.models import User

        data = dict(self.validated_data)
        data.pop("team_id", None)
        member_ids = data.pop("member_ids", None)
        lead_id = data.pop("team_lead_id", "unset")

        project = self.instance or Project(team=self.team, created_by=user)
        for field, value in data.items():
            setattr(project, field, value)
        if lead_id != "unset":
            project.team_lead = User.objects.filter(id=lead_id).first() if lead_id else None
        project.save()
        if member_ids is not None:
            project.members.set(User.objects.filter(id__in=set(member_ids)))
        return project


class GoalWriteSerializer(serializers.Serializer):
    label = PlainTextField(max_length=255, multiline=False)
    done = serializers.BooleanField(required=False)


class MilestoneWriteSerializer(serializers.Serializer):
    label = PlainTextField(max_length=255, multiline=False)
    progress = serializers.IntegerField(min_value=0, max_value=100, required=False)
    target_date = serializers.DateField(required=False, allow_null=True)

