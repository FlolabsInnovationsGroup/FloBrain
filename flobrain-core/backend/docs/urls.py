
from django.urls import path

from .views import (
    AttachmentDetailView,
    AttachmentDownloadView,
    AttachmentListCreateView,
    DocumentAskAIView,
    DocumentDetailView,
    DocumentListCreateView,
    DocumentRecentView,
)

urlpatterns = [
    path("", DocumentListCreateView.as_view(), name="doc-list-create"),
    path("recent/", DocumentRecentView.as_view(), name="doc-recent"),

    path(
        "attachments/",
        AttachmentListCreateView.as_view(),
        name="attachment-list-create",
    ),
    path(
        "attachments/ask/",
        DocumentAskAIView.as_view(),
        name="attachment-ask-ai",
    ),
    path(
        "attachments/<int:attachment_id>/",
        AttachmentDetailView.as_view(),
        name="attachment-detail",
    ),
    path(
        "attachments/<int:attachment_id>/download/",
        AttachmentDownloadView.as_view(),
        name="attachment-download",
    ),

    # Keep the document ID route last.
    path(
        "<int:doc_id>/",
        DocumentDetailView.as_view(),
        name="doc-detail",
    ),
]
