import logging
import os
from typing import Union
from django.contrib.auth.models import AbstractUser
from core import settings
from identity.models.user import User
from dashboard.tasks import email_sender
from identity.enums import VerificationTypes
from identity.services import VerificationTokenService

logger = logging.getLogger(__name__)

# TODO ::: convert to IdentityUtils and switch methods to @staticmethod
def send_signup_email(user: Union[User, AbstractUser]) -> bool:
    """Trigger an email verification event to Celery/RabbitMQ"""
    type = VerificationTypes.EMAIL_VERIFICATION.value
    service = VerificationTokenService(type)

    token = service.generate_token(user=user)
    if token:
        verification_link = service.generate_email_verification_url(token)
        context = {"verification_link": verification_link}

        template = os.path.join(
            settings.BASE_DIR,
            "identity/templates/identity/emails/email_verification.email.html",
        )
        try:
            email_sender.delay("Email Verification", [user.email], template, context)
        except:
            # log exception 
            return False
        return True

    return False


def send_password_changed_email(user: Union[User, AbstractUser]) -> bool:
    """Tell the person their password was just changed, with a link to reset it if it wasn't them.
    The password is already changed by now, so a failure to queue the email must not undo that."""
    context = {"reset_link": f"{settings.FRONTEND_BASE_URL}/identity/forgot-password"}
    template = os.path.join(
        settings.BASE_DIR,
        "identity/templates/identity/emails/password_updated.email.html",
    )
    try:
        email_sender.delay("Your Metton password was changed", [user.email], template, context)
    except Exception:
        logger.exception("Could not queue the password-changed email for user %s", user.pk)
        return False
    return True
