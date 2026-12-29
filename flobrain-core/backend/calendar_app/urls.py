from django.urls import path

from .views import (
    CalendarEventDetailView,
    CalendarEventListCreateView,
    CalendarEventLiveKitTokenView,
    CalendarFeedView,
    EventAttendanceView,
    EventIcsView,
    EventRsvpView,
    TodoDetailView,
    TodoListCreateView,
    UpcomingMeetingsView,
)

urlpatterns = [
    path("events/", CalendarEventListCreateView.as_view(), name="calendar-event-list-create"),
    path("events/feed.ics", CalendarFeedView.as_view(), name="calendar-feed-ics"),
    path("events/<int:event_id>/", CalendarEventDetailView.as_view(), name="calendar-event-detail"),
    path(
        "events/<int:event_id>/livekit-token/",
        CalendarEventLiveKitTokenView.as_view(),
        name="calendar-event-livekit-token",
    ),
    path("events/<int:event_id>/rsvp/", EventRsvpView.as_view(), name="calendar-event-rsvp"),
    path(
        "events/<int:event_id>/attendance/",
        EventAttendanceView.as_view(),
        name="calendar-event-attendance",
    ),
    path("events/<int:event_id>/ics/", EventIcsView.as_view(), name="calendar-event-ics"),
    path("meetings/upcoming/", UpcomingMeetingsView.as_view(), name="calendar-meetings-upcoming"),
    path("todos/", TodoListCreateView.as_view(), name="todo-list-create"),
    path("todos/<int:todo_id>/", TodoDetailView.as_view(), name="todo-detail"),
]