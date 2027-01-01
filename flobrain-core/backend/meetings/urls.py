from django.urls import path

from . import views
from .chat_api import MeetingChatView
from .recording_api import (
    MeetingRecordingListView,
    MeetingRecordingDetailView,
    MeetingRecordingPlayView,
)

urlpatterns = [
    path("", views.MeetingListView.as_view(), name="meeting-list"),
    path("calendar/", views.MeetingCalendarView.as_view(), name="meeting-calendar"),
    path("teams/", views.MeetingTeamsView.as_view(), name="meeting-teams"),
    path("upcoming/", views.UpcomingMeetingsView.as_view(), name="meeting-upcoming"),
    path("<int:meeting_id>/", views.MeetingDetailView.as_view(), name="meeting-detail"),
    path(
        "<int:meeting_id>/reminder/",
        views.MeetingReminderView.as_view(),
        name="meeting-reminder",
    ),
    path(
        "<int:meeting_id>/waiting-room/",
        views.MeetingWaitingRoomView.as_view(),
        name="meeting-waiting-room",
    ),
    path(
        "preferences/",
        views.MeetingPreferencesView.as_view(),
        name="meeting-preferences",
    ),
    path(
        "<int:meeting_id>/chat/",
        MeetingChatView.as_view(),
        name="meeting-chat",
    ),
    path(
        "recordings/",
        MeetingRecordingListView.as_view(),
        name="meeting-recording-list",
    ),
    path(
        "recordings/<int:recording_id>/",
        MeetingRecordingDetailView.as_view(),
        name="meeting-recording-detail",
    ),
    path(
        "recordings/<int:recording_id>/play/",
        MeetingRecordingPlayView.as_view(),
        name="meeting-recording-play",
    ),
]