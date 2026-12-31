"""The Context Gateway's HTTP door, under ``/api/v2/``."""
from django.urls import path

from universal_memory.api.views.context import ContextView

urlpatterns = [path("memory/context/", ContextView.as_view(), name="um-context")]
