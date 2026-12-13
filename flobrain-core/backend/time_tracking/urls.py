from django.urls import path

from . import timer_views, views

urlpatterns = [
    path("start/", views.start_timer, name="time-start"),
    path("stop/", views.stop_timer, name="time-stop"),
    path("pause/", timer_views.pause_session, name="time-pause"),
    path("resume/", timer_views.resume_session, name="time-resume"),
    path("current/", timer_views.current_session, name="time-current"),
    path("entries/", views.list_entries, name="time-entries"),
    path("entries/<int:entry_id>/", timer_views.entry_detail, name="time-entry"),
    path("goals/", timer_views.goals, name="time-goals"),
    path("goals/<uuid:goal_id>/", timer_views.goal_detail, name="time-goal"),
    path("kimai/status/", timer_views.kimai_status, name="time-kimai-status"),
    path("report/me/", views.my_report, name="time-report-me"),
    path(
        "report/team/<int:team_id>/",
        views.team_report,
        name="time-report-team",
    ),
]
