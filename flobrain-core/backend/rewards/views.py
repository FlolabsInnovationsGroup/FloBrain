
from datetime import datetime

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import User
from flobrain.api_support import (
    authenticate,
    unauthorized,
    paginate,
    JWTUserRateThrottle,
)

from .models import FloCashTransaction, MerchItem, Redemption
from .serializers import (
    FloCashTransactionSerializer,
    MerchItemSerializer,
    RedemptionSerializer,
)


def get_flo_cash_balance(user):
    result = FloCashTransaction.objects.filter(user=user).aggregate(
        balance=Sum("amount")
    )
    return result["balance"] or 0


class FloCashView(APIView):
    throttle_classes = [JWTUserRateThrottle]

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        balance = get_flo_cash_balance(user)

        now = timezone.now()
        term_start = timezone.make_aware(
            datetime(now.year, 1, 1)
        )

        earned_this_term = (
            FloCashTransaction.objects.filter(
                user=user,
                type=FloCashTransaction.TYPE_EARNED,
                amount__gt=0,
                created_at__gte=term_start,
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )

        transactions = FloCashTransaction.objects.filter(
            user=user
        ).order_by("-created_at")

        items, meta, error_response = paginate(
            transactions,
            request,
            default_size=25,
            max_size=100,
        )

        if error_response:
            return error_response

        merch = MerchItem.objects.filter(
            active=True,
            stock__gt=0,
        ).order_by("category", "name")

        return Response(
            {
                "balance": balance,
                "earnedThisTerm": earned_this_term,
                "transactions": FloCashTransactionSerializer(
                    items, many=True
                ).data,
                "pagination": meta,
                "merch": MerchItemSerializer(
                    merch, many=True
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class FloCashRedeemView(APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def post(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        item_id = request.data.get("item_id")

        if not item_id:
            return Response(
                {"error": "item_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                # Lock the user first so concurrent redemptions
                # by the same user are serialized.
                locked_user = User.objects.select_for_update().get(
                    pk=user.pk
                )

                item = get_object_or_404(
                    MerchItem.objects.select_for_update(),
                    pk=item_id,
                )

                if not item.active:
                    return Response(
                        {"error": "This item is not available."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if item.stock <= 0:
                    return Response(
                        {"error": "This item is out of stock."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                balance = get_flo_cash_balance(locked_user)

                if balance < item.price:
                    return Response(
                        {
                            "error": "Insufficient Flo Cash balance.",
                            "balance": balance,
                            "price": item.price,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                redemption = Redemption.objects.create(
                    user=locked_user,
                    item=item,
                    price_paid=item.price,
                )

                FloCashTransaction.objects.create(
                    user=locked_user,
                    amount=-item.price,
                    type=FloCashTransaction.TYPE_REDEEMED,
                    reason=f"Redeemed: {item.name}",
                )

                item.stock -= 1
                item.save(update_fields=["stock", "updated_at"])

                new_balance = balance - item.price

            return Response(
                {
                    "message": "Flo Cash redemption successful.",
                    "redemption": RedemptionSerializer(
                        redemption
                    ).data,
                    "balance": new_balance,
                },
                status=status.HTTP_201_CREATED,
            )

        except MerchItem.DoesNotExist:
            return Response(
                {"error": "Merch item not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
