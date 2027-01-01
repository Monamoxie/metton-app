from celery.utils.log import get_task_logger

from core.celery import app

logger = get_task_logger(__name__)


@app.task()
def send_booking_reminders():
    """Run by Celery beat every few minutes."""
    from event.services import BookingReminderService

    sent = BookingReminderService.send_due()
    if sent:
        logger.info("Sent %s booking reminder(s)", sent)
    return sent


@app.task()
def send_booking_thank_yous():
    """Run by Celery beat every few minutes."""
    from event.services import BookingThankYouService

    sent = BookingThankYouService.send_due()
    if sent:
        logger.info("Sent %s thank-you email(s)", sent)
    return sent


@app.task()
def send_review_requests():
    """Run by Celery beat every few minutes."""
    from event.services import ReviewService

    sent = ReviewService.send_due()
    if sent:
        logger.info("Sent %s review request(s)", sent)
    return sent
