from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone

from users.views import get_user_from_request
from .models import Notification


PAGE_SIZE = 20


def notification_data(notification):
    return {
        "id": str(notification.id),
        "title": notification.title,
        "message": notification.message,
        "timestamp": notification.created_at.isoformat(),
        "read": notification.read,
        "type": notification.type,
        "link": notification.link,
    }


@api_view(["GET"])
def notification_list(request):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    notifications = Notification.objects.filter(user=user)

    unread_count = notifications.filter(read_at__isnull=True).count()

    unread_filter = request.query_params.get("unread", "").lower()
    if unread_filter == "true":
        notifications = notifications.filter(read_at__isnull=True)

    try:
        page = max(int(request.query_params.get("page", "1")), 1)
    except (TypeError, ValueError):
        page = 1

    total = notifications.count()
    start = (page - 1) * PAGE_SIZE
    end = start + PAGE_SIZE

    results = notifications[start:end]

    return Response({
        "results": [notification_data(item) for item in results],
        "unread_count": unread_count,
        "page": page,
        "page_size": PAGE_SIZE,
        "total": total,
    })


@api_view(["POST"])
def notification_mark_read(request, notification_id):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        user=user,
    )

    notification.mark_read()

    return Response(notification_data(notification))


@api_view(["POST"])
def notification_read_all(request):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    updated = Notification.objects.filter(
    user=user,
    read_at__isnull=True,
).update(read_at=timezone.now())

    return Response({"marked_read": updated})


@api_view(["DELETE"])
def notification_delete(request, notification_id):
    user = get_user_from_request(request)

    if not user:
        return Response(
            {"detail": "Authentication required. Valid Bearer token required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        user=user,
    )

    notification.delete()

    return Response(status=status.HTTP_204_NO_CONTENT)