from django.contrib import admin

from .models import TimeEntry


@admin.register(TimeEntry)
class TimeEntryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "task",
        "project",
        "started_at",
        "stopped_at",
        "duration_seconds",
    )
    list_filter = ("project",)
    raw_id_fields = ("user", "task", "project")
