from django.urls import path

from .views import (
    MasterclassListView,
    MasterclassDetailView,
    AssignedMasterclassesView,
    MasterclassAssignView,
    MasterclassProgressView,
)

urlpatterns = [
    path("", MasterclassListView.as_view(), name="masterclass-list"),
    path(
        "assigned-to-me/",
        AssignedMasterclassesView.as_view(),
        name="masterclass-assigned-to-me",
    ),
    path(
        "<str:masterclass_id>/",
        MasterclassDetailView.as_view(),
        name="masterclass-detail",
    ),
    path(
        "<str:masterclass_id>/assign/",
        MasterclassAssignView.as_view(),
        name="masterclass-assign",
    ),
    path(
        "<str:masterclass_id>/progress/",
        MasterclassProgressView.as_view(),
        name="masterclass-progress",
    ),
]