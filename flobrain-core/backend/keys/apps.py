from django.apps import AppConfig


class KeysConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "keys"

    def ready(self):
        from . import checks  # noqa: F401  (registers the system check)
