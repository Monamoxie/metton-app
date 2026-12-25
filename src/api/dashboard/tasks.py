import smtplib

from celery.utils.log import get_task_logger
from core.celery import app
from core.services import EmailService

logger = get_task_logger(__name__)


@app.task()
def email_sender(subject, recipients, template, context, attachments=None, booking_id=None):
    """Send one email. Pass booking_id on emails to a booking's guests: if the mail server
    refuses every address, the host is told instead of the failure going unnoticed."""
    try:
        return EmailService.push(
            subject=subject,
            recipients=recipients,
            template=template,
            context=context,
            attachments=attachments,
        )
    except smtplib.SMTPRecipientsRefused as refused:
        if not booking_id:
            raise
        # Imported here: event.services imports this module's package at load time
        from event.services import BookingDeliveryService

        logger.warning("Mail server refused %s for booking %s", list(refused.recipients), booking_id)
        BookingDeliveryService.record_undeliverable(booking_id, list(refused.recipients))
        return 0
