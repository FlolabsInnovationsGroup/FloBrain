from django.contrib import admin

from .models import TimeEntry, TimeGoal


@admin.register(TimeEntry)
class TimeEntryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "task",
        "todo",
        "calendar_event",
        "project",
        "start_time",
        "end_time",
        "duration",
        "status",
    )

    list_filter = ("status", "project")

    raw_id_fields = (
        "user",
        "task",
        "todo",
        "calendar_event",
        "project",
    )

    search_fields = (
        "description",
        "user__username",
        "task__title",
        "todo__title",
        "calendar_event__title",
    )


@admin.register(TimeGoal)
class TimeGoalAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "title",
        "scope",
        "project",
        "task",
        "target_hours",
        "start_date",
        "end_date",
        "period",
    )

    list_filter = ("scope", "period")

    raw_id_fields = ("user", "project", "task")

    search_fields = ("title", "note", "user__username")