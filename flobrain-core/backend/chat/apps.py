from django.apps import AppConfig


class ChatConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'chat'

    def ready(self):
        # Registers the post_delete handler that removes attachment files.
        from . import attachments  # noqa: F401
