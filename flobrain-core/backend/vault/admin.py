from django.contrib import admin

from .models import VaultDocument, VaultFile, VaultStar


@admin.register(VaultFile)
class VaultFileAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "version", "status", "file_type", "uploaded_by", "updated_at")
    list_filter = ("status", "file_type")
    search_fields = ("title", "file_name", "description")
    readonly_fields = (
        "document", "file", "content_type", "size_bytes", "uploaded_by", "reviewed_by",
        "reviewed_at", "superseded_by", "created_at", "updated_at",
    )


@admin.register(VaultDocument)
class VaultDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "project", "created_by", "created_at")
    readonly_fields = ("created_by", "created_at")


@admin.register(VaultStar)
class VaultStarAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "file", "created_at")

    def has_add_permission(self, request):
        return False
