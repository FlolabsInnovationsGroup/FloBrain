from django.urls import path

from . import views

urlpatterns = [
    path("access-tokens/", views.AccessTokenListView.as_view(), name="memory-access-tokens"),
    path(
        "access-tokens/current/",
        views.CurrentAccessTokenView.as_view(),
        name="memory-access-token-current",
    ),
    path(
        "access-tokens/<uuid:token_id>/",
        views.AccessTokenDetailView.as_view(),
        name="memory-access-token-detail",
    ),
    path("gateway/whoami/", views.WhoAmIView.as_view(), name="memory-gateway-whoami"),
    path("gateway/search/", views.MemorySearchView.as_view(), name="memory-gateway-search"),
    path("gateway/memories/", views.MemoryListView.as_view(), name="memory-gateway-list"),
    path(
        "gateway/memories/<str:memory_id>/",
        views.MemoryDetailView.as_view(),
        name="memory-gateway-detail",
    ),
    path("gateway/import/", views.MemoryImportView.as_view(), name="memory-gateway-import"),
    path("gateway/import/text/", views.MemoryImportTextView.as_view(), name="memory-gateway-import-text"),
    path("gateway/import/file/", views.MemoryImportFileView.as_view(), name="memory-gateway-import-file"),
]
