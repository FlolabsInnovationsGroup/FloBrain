from rest_framework import serializers
from django.db import transaction

from flobrain.sanitize import PlainTextField
from .models import Team, TeamMember
from users.models import User
from tasks.models import Task
from projects.serializers import TeamProjectSerializer


def person_name(user):
    """Display name used across V2: the username (set at registration), else the email."""
    return user.username or user.email


def _lead_name(team):
    lead_member = team.members.filter(role="lead").select_related("user").first()
    if lead_member:
        return person_name(lead_member.user)
    return person_name(team.created_by)


class TeamMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    user_name = serializers.SerializerMethodField()

    def get_user_name(self, obj):
        return person_name(obj.user)

    class Meta:
        model = TeamMember
        fields = ["id", "user_id", "user_name", "role", "joined_at"]
        read_only_fields = ["id", "user_id", "user_name", "role", "joined_at"]


class TeamListSerializer(serializers.ModelSerializer):
    lead = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    completed_tasks = serializers.SerializerMethodField()
    total_tasks = serializers.SerializerMethodField()

    def get_lead(self, obj):
        return _lead_name(obj)

    def get_member_count(self, obj):
        return obj.members.count()

    def get_progress(self, obj):
        total = Task.objects.filter(board__team=obj).count()
        if total == 0:
            return 0
        done = Task.objects.filter(board__team=obj, status=Task.STATUS_DONE).count()
        return round(done / total * 100)

    def get_completed_tasks(self, obj):
        return Task.objects.filter(board__team=obj, status=Task.STATUS_DONE).count()

    def get_total_tasks(self, obj):
        return Task.objects.filter(board__team=obj).count()

    class Meta:
        model = Team
        fields = [
            "id", "name", "color", "description", "lead",
            "member_count", "progress", "completed_tasks", "total_tasks",
            "created_at",
        ]
        read_only_fields = fields


class TeamCreatorSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()

    def get_name(self, obj):
        return person_name(obj)

    class Meta:
        model = User
        fields = ["id", "name"]
        read_only_fields = ["id", "name"]


class TeamAddMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = TeamMember
        fields = ["user_id", "role"]
        extra_kwargs = {
            "role": {"default": "member"}
        }

    def validate_user_id(self, value):
        try:
            self.user = User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("User does not exist.")

        # A lead may only add people they can already see in the directory, so
        # adding someone can't be used to reach users outside their circle.
        requester = self.context.get("user")
        if requester is not None:
            from users.directory_views import directory_scope

            if not directory_scope(requester).filter(id=self.user.id).exists():
                raise serializers.ValidationError("User does not exist.")

        return value

    def validate(self, attrs):
        team = self.context["team"]

        if TeamMember.objects.filter(
            team=team,
            user=self.user
        ).exists():
            raise serializers.ValidationError(
                "This user is already a member of this team."
            )

        return attrs

    def create(self, validated_data):
        team = self.context["team"]

        return TeamMember.objects.create(
            team=team,
            user=self.user,
            role=validated_data["role"]
        )

class TeamDetailSerializer(serializers.ModelSerializer):
    created_by = TeamCreatorSerializer(read_only=True)
    members = TeamMemberSerializer(many=True, read_only=True)
    lead = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    completed_tasks = serializers.SerializerMethodField()
    total_tasks = serializers.SerializerMethodField()
    blockers = serializers.SerializerMethodField()
    active_interns = serializers.SerializerMethodField()
    active_projects = serializers.SerializerMethodField()
    projects = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    status_label = serializers.SerializerMethodField()

    def get_status(self, obj):
        from .health import team_health

        self._health = team_health(obj)
        return self._health

    def get_status_label(self, obj):
        from .health import STATUS_LABELS, team_health

        return STATUS_LABELS[getattr(self, "_health", None) or team_health(obj)]

    def get_lead(self, obj):
        return _lead_name(obj)

    def get_member_count(self, obj):
        return obj.members.count()

    def get_progress(self, obj):
        total = Task.objects.filter(board__team=obj).count()
        if total == 0:
            return 0
        done = Task.objects.filter(board__team=obj, status=Task.STATUS_DONE).count()
        return round(done / total * 100)

    def get_completed_tasks(self, obj):
        return Task.objects.filter(board__team=obj, status=Task.STATUS_DONE).count()

    def get_total_tasks(self, obj):
        return Task.objects.filter(board__team=obj).count()

    def get_blockers(self, obj):
        return Task.objects.filter(board__team=obj, status=Task.STATUS_BLOCKED).count()

    def get_active_interns(self, obj):
        return obj.members.filter(role="intern").count()

    def get_active_projects(self, obj):
        return obj.team_projects.exclude(status="completed").count()

    def get_projects(self, obj):
        projects = obj.team_projects.select_related("team").all()
        return TeamProjectSerializer(projects, many=True).data

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "color",
            "description",
            "department",
            "lead",
            "created_by",
            "members",
            "member_count",
            "progress",
            "completed_tasks",
            "total_tasks",
            "blockers",
            "active_interns",
            "active_projects",
            "projects",
            "status",
            "status_label",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


MAX_TEAM_PEOPLE = 100
# When someone appears in several lists, the strongest role wins
# (lead > member > intern): see the order in validate().


class TeamCreateSerializer(serializers.Serializer):
    """POST /api/teams/ (BE-07).

    name (required), description, department, lead_id, co_lead_id,
    member_ids[], intern_ids[]. The creator always joins as a lead, so they
    keep control of the team they made; lead_id and co_lead_id join as
    leads too. Everything is created in one transaction.
    """

    name = PlainTextField(max_length=255, multiline=False)
    description = PlainTextField(max_length=2000, required=False, allow_blank=True, allow_null=True)
    department = PlainTextField(max_length=100, multiline=False, required=False, allow_blank=True)
    lead_id = serializers.UUIDField(required=False, allow_null=True)
    co_lead_id = serializers.UUIDField(required=False, allow_null=True)
    member_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True, max_length=MAX_TEAM_PEOPLE
    )
    intern_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True, max_length=MAX_TEAM_PEOPLE
    )

    def validate(self, attrs):
        wanted = {}
        for key, role in (("intern_ids", "intern"), ("member_ids", "member")):
            for user_id in attrs.get(key) or []:
                wanted[user_id] = role
        for key in ("co_lead_id", "lead_id"):
            if attrs.get(key):
                wanted[attrs[key]] = "lead"
        if len(wanted) > MAX_TEAM_PEOPLE:
            raise serializers.ValidationError(
                {"member_ids": f"A team can be created with at most {MAX_TEAM_PEOPLE} people."}
            )
        found = set(User.objects.filter(id__in=wanted).values_list("id", flat=True))
        missing = sorted(str(u) for u in wanted if u not in found)
        if missing:
            raise serializers.ValidationError({"member_ids": f"Unknown users: {', '.join(missing)}"})
        attrs["_people"] = wanted
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["user"]
        people = dict(validated_data.pop("_people", {}))
        people[user.id] = "lead"

        team = Team.objects.create(
            created_by=user,
            name=validated_data["name"],
            description=validated_data.get("description"),
            department=validated_data.get("department") or "",
        )
        TeamMember.objects.bulk_create(
            [TeamMember(team=team, user_id=uid, role=role) for uid, role in people.items()]
        )
        return team