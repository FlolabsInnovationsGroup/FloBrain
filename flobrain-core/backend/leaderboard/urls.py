from django.urls import path

from .views import (
    LeaderboardBadgesView,
    LeaderboardChallengesView,
    LeaderboardOverviewView,
    LeaderboardPointsView,
    LeaderboardRankingsView,
)

urlpatterns = [
    path("overview/", LeaderboardOverviewView.as_view(), name="leaderboard-overview"),
    path("rankings/", LeaderboardRankingsView.as_view(), name="leaderboard-rankings"),
    path("badges/", LeaderboardBadgesView.as_view(), name="leaderboard-badges"),
    path("challenges/", LeaderboardChallengesView.as_view(), name="leaderboard-challenges"),
    path("points/", LeaderboardPointsView.as_view(), name="leaderboard-points"),
]
