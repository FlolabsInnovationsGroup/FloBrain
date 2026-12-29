import logging

from celery import shared_task

from .email_codes import PASSWORD_RESET, send_code
from .models import User

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def send_password_reset_code(user_id: str) -> None:
    """Runs in the worker so the reset request answers the same way, in the
    same time, whether or not the address has an account."""
    user = getattr(User, "objects").filter(id=user_id).first()
    if user is None:
        return
    result = send_code(user, PASSWORD_RESET)
    if not result.sent and result.retry_after is None:
        logger.warning("Password reset code for user %s was not delivered", user_id)
