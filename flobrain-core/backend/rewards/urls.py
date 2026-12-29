
from django.urls import path

from .views import FloCashView, FloCashRedeemView

urlpatterns = [
    path("", FloCashView.as_view(), name="flo-cash"),
    path("redeem/", FloCashRedeemView.as_view(), name="flo-cash-redeem"),
]
