from django.urls import path

from . import views

urlpatterns = [
    path("", views.notification_list, name="notification-list"),
    path("read-all/", views.notification_read_all, name="notification-read-all"),
    path(
        "<uuid:notification_id>/read/",
        views.notification_mark_read,
        name="notification-mark-read",
    ),
    path(
        "<uuid:notification_id>/",
        views.notification_delete,
        name="notification-delete",
    ),
]