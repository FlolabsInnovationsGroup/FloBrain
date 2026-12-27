import logging

from django.core.exceptions import ValidationError

from .models import Notification

logger = logging.getLogger(__name__)


def notify(user, type, title, message, link=""):
    """
    Create a notification without allowing notification errors
    to interrupt the original application action.
    """
    try:
        notification = Notification(
            user=user,
            type=type,
            title=title,
            message=message,
            link=link or "",
        )
        notification.full_clean()
        notification.save()
        return notification

    except Exception:
        logger.exception(
            "Failed to create notification for user %s",
            getattr(user, "id", None),
        )
        return None