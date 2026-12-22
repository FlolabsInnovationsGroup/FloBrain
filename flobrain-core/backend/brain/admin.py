from django.contrib import admin
from django.core.cache import cache

from .models import Chat, Message, QuickPrompt


@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "created_at", "updated_at")
    list_filter = ("created_at",)
    search_fields = ("title",)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "chat", "role", "text_preview", "created_at")

    @admin.display(description="Text")
    def text_preview(self, obj):
        return (
            (obj.text or "")[:50] + "..."
            if obj.text and len(obj.text) > 50
            else (obj.text or "")
        )


@admin.register(QuickPrompt)
class QuickPromptAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "category", "is_active", "display_order")
    list_filter = ("category", "is_active")
    search_fields = ("title", "description", "prompt")
    list_editable = ("is_active", "display_order")
    ordering = ("display_order", "id")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        cache.delete("brain:quick_prompts:v1")

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        cache.delete("brain:quick_prompts:v1")

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)
        cache.delete("brain:quick_prompts:v1")