from django.urls import path

from . import views

urlpatterns = [
    path("", views.MeetingListView.as_view(), name="meeting-list"),
    path("calendar/", views.MeetingCalendarView.as_view(), name="meeting-calendar"),
    path("teams/", views.MeetingTeamsView.as_view(), name="meeting-teams"),
    path("upcoming/", views.UpcomingMeetingsView.as_view(), name="meeting-upcoming"),
    path("<int:meeting_id>/", views.MeetingDetailView.as_view(), name="meeting-detail"),
    path("preferences/", views.MeetingPreferencesView.as_view(), name="meeting-preferences"),
]