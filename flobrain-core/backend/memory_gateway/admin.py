from django.contrib import admin

from .models import MemoryAccessToken


@admin.register(MemoryAccessToken)
class MemoryAccessTokenAdmin(admin.ModelAdmin):
    """Look up and revoke (set revoked_at). Tokens are created through the API only."""

    list_display = ("id", "user", "label", "token_prefix", "can_write", "created_at", "expires_at", "revoked_at")
    list_filter = ("can_write",)
    search_fields = ("label", "token_prefix", "user__email")
    readonly_fields = (
        "id", "user", "label", "token_prefix", "can_write", "created_at", "last_used_at", "expires_at",
    )
    fields = (*readonly_fields, "revoked_at")

    def has_add_permission(self, request):
        return False
