from rest_framework import serializers

from .goals import goal_percent, goal_status, today
from .models import TimeGoal
from .reports import hours

# The link each scope needs; "general" needs none.
LINKS = {
    TimeGoal.Scope.PROJECT: "project_id",
    TimeGoal.Scope.TASK: "task_id",
}


class TimeGoalSerializer(serializers.ModelSerializer):
    """
    Checks everything except access to the project or task, which the views
    check because it answers 404.

    Reading needs goals from goals.goals_with_progress().
    """

    project_id = serializers.IntegerField(required=False, allow_null=True)
    project_name = serializers.CharField(
        source="project.name", read_only=True, default=None
    )
    task_id = serializers.IntegerField(required=False, allow_null=True)
    task_title = serializers.CharField(
        source="task.title", read_only=True, default=None
    )
    target_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, coerce_to_string=False
    )
    tracked_hours = serializers.SerializerMethodField()
    percent = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = TimeGoal
        fields = [
            "id",
            "title",
            "scope",
            "project_id",
            "project_name",
            "task_id",
            "task_title",
            "target_hours",
            "start_date",
            "end_date",
            "note",
            "created_at",
            "tracked_hours",
            "percent",
            "status",
        ]
        read_only_fields = ["id", "created_at"]

    def get_tracked_hours(self, goal):
        return hours(goal.tracked_seconds)

    def get_percent(self, goal):
        return goal_percent(goal.tracked_seconds, goal.target_hours)

    def get_status(self, goal):
        return goal_status(
            goal.tracked_seconds,
            goal.target_hours,
            goal.start_date,
            goal.end_date,
            today(),
        )

    def validate_target_hours(self, value):
        if not 0 < value <= 1000:
            raise serializers.ValidationError(
                "Target hours must be more than 0 and at most 1000."
            )
        return value

    def validate(self, attrs):
        def effective(name):
            return attrs.get(name, getattr(self.instance, name, None))

        if effective("end_date") < effective("start_date"):
            raise serializers.ValidationError(
                {"end_date": "End date must be on or after the start date."}
            )

        needed = LINKS.get(effective("scope"))
        for link in LINKS.values():
            if link == needed:
                if effective(link) is None:
                    raise serializers.ValidationError(
                        {link: "This field is required for this scope."}
                    )
            elif attrs.get(link) is not None:
                raise serializers.ValidationError(
                    {link: "This field does not match the goal's scope."}
                )
            else:
                # Changing the scope drops the old link.
                attrs[link] = None

        return attrs
