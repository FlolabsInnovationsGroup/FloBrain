from django.urls import path

from . import views

urlpatterns = [
    path("files/", views.vault_files, name="vault-files"),
    path("files/duplicates/", views.vault_duplicates, name="vault-duplicates"),
    path("files/<int:file_id>/", views.vault_file_detail, name="vault-file-detail"),
    path("files/<int:file_id>/download/", views.vault_file_download, name="vault-file-download"),
    path("filters/", views.vault_filters, name="vault-filters"),
    path("approvals/", views.vault_approvals, name="vault-approvals"),
    path("approvals/<int:file_id>/", views.vault_review, name="vault-review"),
]
