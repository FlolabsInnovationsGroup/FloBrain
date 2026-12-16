from django.urls import path

from .views import PublicChatView

urlpatterns = [
    # Matches the endpoint Space Buddy expects (with and without trailing slash).
    path(
        "api/v2/public/chat/<uuid:site_key>/messages",
        PublicChatView.as_view(),
        name="webchat_public_messages",
    ),
    path(
        "api/v2/public/chat/<uuid:site_key>/messages/",
        PublicChatView.as_view(),
        name="webchat_public_messages_slash",
    ),
]
