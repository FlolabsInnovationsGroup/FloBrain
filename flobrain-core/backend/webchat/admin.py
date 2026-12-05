from django.contrib import admin

from .models import WebChatChannel


@admin.register(WebChatChannel)
class WebChatChannelAdmin(admin.ModelAdmin):
    list_display = ["name", "site_key", "is_active", "created_at"]
    list_filter = ["is_active"]
    search_fields = ["name"]
    readonly_fields = ["site_key", "created_at", "updated_at"]
    fieldsets = [
        (None, {"fields": ["name", "site_key", "is_active"]}),
        ("Access control", {"fields": ["allowed_origins"]}),
        ("AI behaviour", {"fields": ["system_prompt"]}),
        ("Timestamps", {"fields": ["created_at", "updated_at"], "classes": ["collapse"]}),
    ]
