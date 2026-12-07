from django.contrib import admin

from .models import TimeEntry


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