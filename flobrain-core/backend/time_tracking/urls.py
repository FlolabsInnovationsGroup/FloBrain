from django.urls import path

from . import goal_views, views

urlpatterns = [
    path("start/", views.start_timer, name="time-start"),
    path("stop/", views.stop_timer, name="time-stop"),
    path("entries/", views.list_entries, name="time-entries"),
    path("report/me/", views.my_report, name="time-report-me"),
    path(
        "report/team/<int:team_id>/",
        views.team_report,
        name="time-report-team",
    ),
    path("goals/", goal_views.goal_list_create, name="time-goals"),
    path(
        "goals/<int:pk>/",
        goal_views.goal_detail,
        name="time-goal-detail",
    ),
]
