from django.apps import AppConfig


class NotionSyncConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "notion_sync"
    verbose_name = "Notion sync"
