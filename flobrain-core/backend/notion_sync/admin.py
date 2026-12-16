from django.contrib import admin

from .models import NotionMasterclass, NotionMember, NotionSyncState, NotionTask, NotionTeam


@admin.register(NotionTeam)
class NotionTeamAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "masterclass_count", "synced_at")
    search_fields = ("name",)


@admin.register(NotionMember)
class NotionMemberAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "role", "status", "user")
    search_fields = ("name", "email")
    list_filter = ("role", "status")


@admin.register(NotionTask)
class NotionTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "priority", "due_end", "synced_at")
    search_fields = ("title",)
    list_filter = ("status",)


@admin.register(NotionSyncState)
class NotionSyncStateAdmin(admin.ModelAdmin):
    list_display = ("source", "last_success_at", "last_full_sync_at", "last_count", "last_error")


@admin.register(NotionMasterclass)
class NotionMasterclassAdmin(admin.ModelAdmin):
    list_display = ("name", "archived", "url", "last_edited_time", "synced_at")
    search_fields = ("name",)
    list_filter = ("archived",)
