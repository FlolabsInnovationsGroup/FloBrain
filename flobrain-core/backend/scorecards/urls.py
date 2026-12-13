from django.urls import path

from .views import ScorecardDetailView, ScorecardListView, ScorecardPdfView, ScorecardSubmitView

urlpatterns = [
    path("", ScorecardListView.as_view(), name="scorecard-list"),
    path("<uuid:intern_id>/", ScorecardDetailView.as_view(), name="scorecard-detail"),
    path("<uuid:intern_id>/pdf/", ScorecardPdfView.as_view(), name="scorecard-pdf"),
    path("<uuid:intern_id>/submit/", ScorecardSubmitView.as_view(), name="scorecard-submit"),
]
