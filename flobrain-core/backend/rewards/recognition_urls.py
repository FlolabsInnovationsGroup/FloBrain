from django.urls import path

from .recognition_views import RecognitionView

urlpatterns = [
    path("", RecognitionView.as_view(), name="recognitions"),
]
