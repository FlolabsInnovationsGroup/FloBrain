from django.urls import path

from .views import InternDashboardView, LeadershipSummaryView

urlpatterns = [
    path("api/leadership/summary/", LeadershipSummaryView.as_view(), name="leadership-summary"),
    path("api/me/intern-dashboard/", InternDashboardView.as_view(), name="intern-dashboard"),
]
