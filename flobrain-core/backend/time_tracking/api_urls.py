
from django.urls import path

from . import api_views

urlpatterns = [
    path(
        "",
        api_views.time_entry_list_create,
        name="time-entry-list-create",
    ),
    path(
        "active/",
        api_views.active_time_entry,
        name="time-entry-active",
    ),
    path(
        "stop/",
        api_views.stop_time_entry,
        name="time-entry-stop",
    ),
    path(
        "<int:pk>/",
        api_views.time_entry_detail,
        name="time-entry-detail",
    ),
]