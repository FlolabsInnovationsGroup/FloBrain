"""
URL configuration for flobrain project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""


from django.contrib import admin
from django.urls import include, path

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/meetings/", include("meetings.urls")),


    # Existing app routes
    path("", include("users.urls")),
    path("", include("memory.urls")),
    path("", include("dashboard.urls")),
    path("", include("brain.urls")),
    path("", include("model_registry.urls")),
    path("", include("contact.urls")),
    path("api/notifications/", include("notifications.urls")),

    #masterclasses
    path("api/masterclasses/", include("masterclasses.urls")),
    path("api/scorecards/", include("scorecards.urls")),
    path("api/flo-cash/", include("rewards.urls")),
    path("api/recognitions/", include("rewards.recognition_urls")),
    path("api/leaderboard/", include("leaderboard.urls")),

    # Personal Kanban task routesdocker compose exec web sh -c "grep -n -A65 -B10 'def get_user_from_request' users/views.py"
    path("api/tasks/", include("tasks.urls")),
    path("api/reports/", include("tasks.report_urls")),
    path("api/time-entries/", include("time_tracking.api_urls")),
    path("api/chat/", include("chat.urls")),
    path("api/livekit/", include("livekit_integration.urls")),

    # Swagger / API docs
    path(
        "api/schema/",
        SpectacularAPIView.as_view(),
        name="schema"
    ),
    path(
        "api/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui"
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc"
    ),

    path("api/teams/", include("teams.urls")),
    path("api/usage/", include("usage.urls")),
    path("", include("keys.urls")),
    path("api/projects/", include("projects.urls")),
    path("api/time/", include("time_tracking.urls")),
    path("api/docs/", include("docs.urls")),
    path("api/calendar/", include("calendar_app.urls")),
    path("", include("webchat.urls")),
    path("", include("leadership.urls")),
    path("api/activity/", include("activity.urls")),
    path("api/vault/", include("vault.urls")),
    path("api/integrations/notion/", include("notion_sync.urls")),

    # Universal Memory: empty unless UM_ENABLED is on.
    path("api/v2/", include("universal_memory.urls")),
]

# Uploaded files (MEDIA_ROOT) are deliberately NOT served by URL: every upload
# is private and is downloaded through an authenticated endpoint
# (docs, vault, chat and task download views).
