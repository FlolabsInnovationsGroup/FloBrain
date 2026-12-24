from django.contrib import admin

from .models import MasterclassAssignment


@admin.register(MasterclassAssignment)
class MasterclassAssignmentAdmin(admin.ModelAdmin):
    list_display = ("user", "masterclass", "status", "progress", "due_date", "completed_at")
    list_filter = ("status",)
    search_fields = ("user__email", "user__username", "masterclass__name")
    raw_id_fields = ("user", "assigned_by", "masterclass")
