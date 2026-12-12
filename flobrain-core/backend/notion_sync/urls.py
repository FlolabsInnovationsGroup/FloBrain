from django.urls import path

from .views import NotionStatusView, NotionSyncTriggerView

urlpatterns = [
    path("status/", NotionStatusView.as_view(), name="notion-status"),
    path("sync/", NotionSyncTriggerView.as_view(), name="notion-sync"),
]
