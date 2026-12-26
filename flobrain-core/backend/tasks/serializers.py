from rest_framework import serializers

from flobrain.sanitize import PlainTextField, PlainTextListField
from teams.models import TeamMember
from users.models import User

from .models import Board, Task, TaskComment


def user_display_name(user):
    full_name = getattr(user, "full_name", None)
    if isinstance(full_name, str) and full_name.strip():
        return full_name.strip()

    username = getattr(user, "username", None)
    if isinstance(username, str) and username.strip():
        return username.strip()

    return user.email


def user_ref(user):
    """{"id", "name"} for a user, or None."""
    if user is None:
        return None
    return {"id": str(user.id), "name": user_display_name(user)}


def project_ref(project):
    if project is None:
        return None
    return {"id": project.id, "name": project.name}


# The V2 frontend's status vocabulary. Read: ui_status(); write: the
# TaskWriteSerializer accepts these as aliases of the stored statuses.
UI_STATUS_WRITE_MAP = {
    "active": Task.STATUS_IN_PROGRESS,
    "pending": Task.STATUS_TODO,
    "completed": Task.STATUS_DONE,
    "inactive": Task.STATUS_BLOCKED,
}


def ui_status(task, today=None):
    """active | pending | overdue | inactive | completed."""
    from django.utils import timezone

    if task.status == Task.STATUS_DONE:
        return "completed"
    if task.status == Task.STATUS_BLOCKED:
        return "inactive"
    if task.due_date and task.due_date < (today or timezone.localdate()):
        return "overdue"
    if task.status in (Task.STATUS_IN_PROGRESS, Task.STATUS_IN_REVIEW):
        return "active"
    return "pending"


def team_ref(task):
    board = task.board
    if board.board_type == Board.BOARD_TYPE_TEAM and board.team_id:
        return {"id": board.team_id, "name": board.team.name}
    return None


class TaskRelationsMixin(serializers.Serializer):
    """Read-only V2 fields shared by the task serializers (BE-02/BE-03)."""

    team_info = serializers.SerializerMethodField()
    ui_status = serializers.SerializerMethodField()
    project_info = serializers.SerializerMethodField()
    project_manager_info = serializers.SerializerMethodField()
    assignees_info = serializers.SerializerMethodField()
    created_by_user = serializers.SerializerMethodField()

    def get_team_info(self, obj):
        return team_ref(obj)

    def get_ui_status(self, obj):
        return ui_status(obj)

    def get_project_info(self, obj):
        return project_ref(obj.project) if obj.project_id else None

    def get_project_manager_info(self, obj):
        return user_ref(obj.project_manager) if obj.project_manager_id else None

    def get_assignees_info(self, obj):
        return [user_ref(u) for u in obj.assignees.all().order_by("email")]

    def get_created_by_user(self, obj):
        return user_ref(obj.created_by)


V2_TASK_FIELDS = (
    "team_info",
    "ui_status",
    "project_info",
    "project_manager_info",
    "assignees_info",
    "created_by_user",
    "sections",
    "completed_at",
)


class TaskCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = TaskComment
        fields = ["id", "author_name", "body", "kind", "created_at"]
        read_only_fields = ["id", "author_name", "kind", "created_at"]

    def get_author_name(self, obj):
        return user_display_name(obj.author)


class TaskListSerializer(serializers.ModelSerializer):
    assigned_to = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "status",
            "priority",
            "assigned_to",
            "due_date",
        ]
        read_only_fields = fields

    def get_assigned_to(self, obj):
        user = obj.assigned_to
        if user is None:
            return None

        return {
            "id": str(user.id),
            "name": user_display_name(user),
        }


class TaskDetailSerializer(TaskRelationsMixin, serializers.ModelSerializer):
    comments = TaskCommentSerializer(many=True, read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "board",
            "created_by",
            "assigned_to",
            "due_date",
            "created_at",
            "updated_at",
            "completed_at",
            "completed_by",
            "project",
            "project_manager",
            "sections",
            "team_info",
            "ui_status",
            "project_info",
            "project_manager_info",
            "assignees_info",
            "created_by_user",
            "comments",
        ]
        read_only_fields = fields


class TaskCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ["title", "description", "priority", "due_date"]
        extra_kwargs = {
            "title": {
                "write_only": True,
                "allow_blank": True,
                "trim_whitespace": False,
            },
            "description": {
                "write_only": True,
                "required": False,
                "allow_blank": True,
            },
            "priority": {
                "write_only": True,
                "required": False,
            },
            "due_date": {
                "write_only": True,
                "required": False,
                "allow_null": True,
            },
        }

    def validate_title(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Title cannot be blank.")
        return cleaned

    def validate(self, attrs):
        errors = {}
        if "board" in self.initial_data:
            errors["board"] = "This field cannot be set by the client."
        if "created_by" in self.initial_data:
            errors["created_by"] = "This field cannot be set by the client."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class TaskUpdateSerializer(serializers.ModelSerializer):
    # Same sanitising as the V2 task endpoints, so board edits can't store HTML.
    title = PlainTextField(max_length=255, multiline=False, required=False)
    description = PlainTextField(max_length=10000, required=False, allow_blank=True)
    # Kanban moves may use the V2 vocabulary too (active, pending, ...), like
    # PATCH /api/tasks/{id}/ does.
    status = serializers.ChoiceField(
        choices=[c[0] for c in Task.STATUS_CHOICES] + list(UI_STATUS_WRITE_MAP),
        required=False,
    )
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Task
        fields = [
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "assigned_to",
        ]
        extra_kwargs = {
            "priority": {"required": False},
            "due_date": {"required": False, "allow_null": True},
        }

    def _get_board(self):
        if self.instance is not None and self.instance.board_id:
            return self.instance.board
        return self.context.get("board")

    def validate_status(self, value):
        return UI_STATUS_WRITE_MAP.get(value, value)

    def validate_assigned_to(self, assigned_to):
        if assigned_to is None:
            return assigned_to

        board = self._get_board()
        if board is None:
            raise serializers.ValidationError(
                "A board is required to validate the assigned user."
            )

        if board.board_type == Board.BOARD_TYPE_TEAM:
            is_member = TeamMember.objects.filter(
                team_id=board.team_id,
                user=assigned_to,
            ).exists()
            if not is_member:
                raise serializers.ValidationError(
                    "Assigned user is not a member of this team."
                )
            return assigned_to

        # Personal board: same rule as the V2 path (PATCH /api/tasks/{id}/), so the
        # legacy kanban route can't push a task to an unrelated user.
        owner = getattr(self.instance, "created_by", None)
        if owner is None or assigned_to.id not in _people_allowed_on_board(board, owner):
            raise serializers.ValidationError(
                "You can only assign this task to yourself or someone on one of your teams."
            )

        return assigned_to

    def update(self, instance, validated_data):
        task = super().update(instance, validated_data)
        # Keep the primary assignee and the assignees list consistent.
        if validated_data.get("assigned_to") is not None:
            task.assignees.add(validated_data["assigned_to"])
        return task


class BoardSerializer(serializers.ModelSerializer):
    task_count = serializers.SerializerMethodField()

    class Meta:
        model = Board
        fields = ["id", "name", "board_type", "task_count"]
        read_only_fields = ["id", "task_count"]

    def get_task_count(self, obj):
        annotated = obj.__dict__.get("task_count")
        if annotated is not None:
            return annotated
        return obj.tasks.count()


# Kanban views still read and write tasks through this serializer.
class TaskSerializer(TaskRelationsMixin, serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = (
            "id",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "created_at",
            "updated_at",
        ) + V2_TASK_FIELDS
        read_only_fields = ("id", "created_at", "updated_at") + V2_TASK_FIELDS


SECTION_TEXT_KEYS = ("objective", "context")
SECTION_LIST_KEYS = ("requirements", "steps", "deliverables", "acceptance_criteria")


class TaskSectionsSerializer(serializers.Serializer):
    """The structured brief on the create-task form (BE-03)."""

    objective = PlainTextField(max_length=5000, required=False, allow_blank=True)
    context = PlainTextField(max_length=5000, required=False, allow_blank=True)
    requirements = PlainTextListField(required=False)
    steps = PlainTextListField(required=False)
    deliverables = PlainTextListField(required=False)
    acceptance_criteria = PlainTextListField(required=False)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected an object.")
        unknown = set(data) - set(SECTION_TEXT_KEYS) - set(SECTION_LIST_KEYS)
        if unknown:
            raise serializers.ValidationError(
                {key: "Unknown section." for key in sorted(unknown)}
            )
        return super().to_internal_value(data)


class TaskWriteSerializer(serializers.Serializer):
    """Validates task create/update bodies for the V2 fields (BE-02/BE-03).

    Context: ``board`` (the task's board) and ``user`` (requester). Access
    rules that depend on who is asking (lead-only assignment) are enforced
    by the views; this serializer checks the values are valid for the board.
    """

    title = PlainTextField(max_length=255, multiline=False, required=False)
    description = PlainTextField(max_length=10000, required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[c[0] for c in Task.STATUS_CHOICES] + list(UI_STATUS_WRITE_MAP),
        required=False,
    )

    def validate_status(self, value):
        return UI_STATUS_WRITE_MAP.get(value, value)
    priority = serializers.ChoiceField(choices=Task.PRIORITY_CHOICES, required=False)
    due_date = serializers.DateField(required=False, allow_null=True)
    project_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    project_manager_id = serializers.UUIDField(required=False, allow_null=True)
    assignee_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
        max_length=20,
    )
    sections = TaskSectionsSerializer(required=False)

    FORBIDDEN_KEYS = ("board", "board_id", "created_by", "created_by_id",
                      "completed_by", "completed_at", "id")

    def validate(self, attrs):
        errors = {}
        for key in self.FORBIDDEN_KEYS:
            if key in self.initial_data:
                errors[key] = "This field cannot be set by the client."
        if errors:
            raise serializers.ValidationError(errors)
        if self.instance is None and not attrs.get("title"):
            raise serializers.ValidationError({"title": "This field is required."})

        board = self.context["board"]
        user = self.context["user"]
        allowed_people = _people_allowed_on_board(board, user)

        if "project_id" in attrs:
            attrs["project"] = _validate_project(attrs.pop("project_id"), board, user)

        if "project_manager_id" in attrs:
            pm_id = attrs.pop("project_manager_id")
            if pm_id is None:
                attrs["project_manager"] = None
            else:
                pm = User.objects.filter(id=pm_id).first()
                if pm is None or (allowed_people is not None and pm.id not in allowed_people):
                    raise serializers.ValidationError(
                        {"project_manager_id": "Must be a member of this task's team."}
                    )
                attrs["project_manager"] = pm

        if "assignee_ids" in attrs:
            ids = list(dict.fromkeys(attrs.pop("assignee_ids")))
            users = {u.id: u for u in User.objects.filter(id__in=ids)}
            missing = [str(i) for i in ids if i not in users]
            if missing:
                raise serializers.ValidationError({"assignee_ids": f"Unknown users: {', '.join(missing)}"})
            if allowed_people is not None:
                outsiders = [str(i) for i in ids if i not in allowed_people]
                if outsiders:
                    raise serializers.ValidationError(
                        {"assignee_ids": "Every assignee must be a member of this task's team."}
                    )
            attrs["assignees"] = [users[i] for i in ids]
        return attrs


def _people_allowed_on_board(board, user):
    """User ids that may be assigned on ``board``; None means "any user"."""
    if board.board_type == Board.BOARD_TYPE_TEAM:
        return set(
            TeamMember.objects.filter(team_id=board.team_id).values_list("user_id", flat=True)
        )
    # Personal board: the owner plus anyone sharing a team with them.
    my_teams = TeamMember.objects.filter(user=user).values("team_id")
    allowed = set(
        TeamMember.objects.filter(team_id__in=my_teams).values_list("user_id", flat=True)
    )
    allowed.add(user.id)
    return allowed


def _validate_project(project_id, board, user):
    if project_id is None:
        return None
    from projects.models import Project

    project = Project.objects.filter(id=project_id).select_related("team").first()
    if project is None:
        raise serializers.ValidationError({"project_id": "Project not found."})
    if board.board_type == Board.BOARD_TYPE_TEAM:
        if project.team_id != board.team_id:
            raise serializers.ValidationError(
                {"project_id": "Project must belong to this board's team."}
            )
    elif not TeamMember.objects.filter(team_id=project.team_id, user=user).exists():
        raise serializers.ValidationError(
            {"project_id": "You can only link projects of teams you belong to."}
        )
    return project
