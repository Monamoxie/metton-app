import logging
import os
from zoneinfo import ZoneInfo

from core import settings
from event.enums import BookingStatus, RecurrenceTypes
from event.exceptions import ScheduleNotFoundError
from event.models import Event
from event.services.booking_invite_service import BookingInviteService
from event.services.booking_manage_service import BookingManageService
from event.services.schedule_service import ScheduleService

logger = logging.getLogger(__name__)

EMAIL_TEMPLATE_DIR = os.path.join(settings.BASE_DIR, "event/templates/event/emails")
STATUS_TEMPLATE = os.path.join(EMAIL_TEMPLATE_DIR, "booking_status.email.html")


def send_booking_confirmation_emails(event: Event) -> bool:
    """Trigger booking confirmation emails (guest + host), each with an .ics invite, via
    Celery/RabbitMQ. Runs after the booking is committed, so a failure here is logged
    instead of failing a booking that has already been saved."""
    # Imported here: dashboard.tasks -> core.services -> event.services -> this module
    from dashboard.tasks import email_sender

    try:
        host = event.user
        host_name = host.name or host.email
        guest_emails = BookingInviteService.guest_emails(event)
        attachment = [
            BookingInviteService.FILENAME,
            BookingInviteService.build_ics(event, host_name, host.email),
            BookingInviteService.MIMETYPE,
        ]

        context = _booking_context(event)

        email_sender.delay(
            f"Confirmed: {context['title']}",
            guest_emails,
            os.path.join(EMAIL_TEMPLATE_DIR, "booking_confirmation_guest.email.html"),
            {
                **context,
                "when": _describe_when(event, event.timezone),
                "manage_url": BookingManageService.manage_url(event),
            },
            [attachment],
            booking_id=str(event.id),
        )
        email_sender.delay(
            f"New booking: {context['title']}",
            [host.email],
            os.path.join(EMAIL_TEMPLATE_DIR, "booking_confirmation_host.email.html"),
            {**context, "when": _describe_when(event, _host_timezone(event))},
            [attachment],
        )
    except Exception:
        logger.exception("Failed to send booking confirmation emails for %s", event.id)
        return False

    return True


def send_booking_request_emails(event: Event) -> bool:
    """A booking that needs the host's approval: tell the guest it's been received and the
    host there's a request waiting. No .ics yet - that goes out once it's accepted."""
    from dashboard.tasks import email_sender

    try:
        host = event.user
        context = _booking_context(event)
        guest_emails = BookingInviteService.guest_emails(event)

        email_sender.delay(
            f"Request received: {context['title']}",
            guest_emails,
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "Request received",
                "message": f"Your booking request has been sent to {context['host_name']}. "
                "You'll get another email once they respond.",
                "when": _describe_when(event, event.timezone),
                "manage_url": BookingManageService.manage_url(event),
            },
            booking_id=str(event.id),
        )
        email_sender.delay(
            f"Booking request: {context['title']}",
            [host.email],
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "New booking request",
                "message": f"{context['guest_emails']} asked to book time with you. "
                "Accept or decline it from your calendar on Metton.",
                "when": _describe_when(event, _host_timezone(event)),
            },
        )
    except Exception:
        logger.exception("Failed to send booking request emails for %s", event.id)
        return False

    return True


def send_booking_declined_email(event: Event, time_taken: bool = False) -> bool:
    from dashboard.tasks import email_sender

    try:
        context = _booking_context(event)

        email_sender.delay(
            f"Declined: {context['title']}",
            BookingInviteService.guest_emails(event),
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "Booking declined",
                "message": (
                    "That time has been taken. "
                    if time_taken
                    else f"{context['host_name']} can't make this time. "
                )
                + "You're welcome to book another slot.",
                "when": _describe_when(event, event.timezone),
            },
            booking_id=str(event.id),
        )
    except Exception:
        logger.exception("Failed to send booking declined email for %s", event.id)
        return False

    return True


def send_booking_cancelled_emails(
    event: Event, cancelled_by: str, previous_status: str = ""
) -> bool:
    """Tell both sides a booking was called off. If a calendar invite was ever sent (the
    booking had been confirmed) a CANCEL goes with it, so it comes off their calendars."""
    from dashboard.tasks import email_sender

    try:
        host = event.user
        context = _booking_context(event)
        guest_emails = BookingInviteService.guest_emails(event)
        guest_label = ", ".join(guest_emails)

        attachments = None
        if previous_status == BookingStatus.CONFIRMED.value:
            attachments = [
                [
                    BookingInviteService.FILENAME,
                    BookingInviteService.build_ics(
                        event, context["host_name"], host.email, cancelled=True
                    ),
                    BookingInviteService.CANCEL_MIMETYPE,
                ]
            ]

        by_host = cancelled_by == "host"
        email_sender.delay(
            f"Cancelled: {context['title']}",
            guest_emails,
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "Booking cancelled",
                "message": f"{context['host_name']} has cancelled this booking."
                if by_host
                else "You cancelled this booking.",
                "when": _describe_when(event, event.timezone),
            },
            attachments,
            booking_id=str(event.id),
        )
        email_sender.delay(
            f"Cancelled: {context['title']}",
            [host.email],
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "Booking cancelled",
                "message": "You cancelled this booking."
                if by_host
                else f"{guest_label} cancelled this booking.",
                "when": _describe_when(event, _host_timezone(event)),
            },
            attachments,
        )
    except Exception:
        logger.exception("Failed to send booking cancelled emails for %s", event.id)
        return False

    return True


def send_booking_rescheduled_emails(event: Event) -> bool:
    """A booking moved to a new time. Confirmed: both sides get the new time and an updated
    invite (same UID, higher SEQUENCE, so it replaces the old one). Back to pending: the
    host is asked to approve the new time and the guest is told it's waiting."""
    from dashboard.tasks import email_sender

    try:
        host = event.user
        context = _booking_context(event)
        guest_emails = BookingInviteService.guest_emails(event)
        guest_when = _describe_when(event, event.timezone)
        host_when = _describe_when(event, _host_timezone(event))
        manage_url = BookingManageService.manage_url(event)

        if event.status == BookingStatus.CONFIRMED.value:
            attachment = [
                [
                    BookingInviteService.FILENAME,
                    BookingInviteService.build_ics(event, context["host_name"], host.email),
                    BookingInviteService.MIMETYPE,
                ]
            ]
            guest_message = f"Your booking with {context['host_name']} has moved to the time below."
            host_message = f"{guest_emails[0] if guest_emails else 'The guest'} moved this booking to the time below."
            guest_heading = host_heading = "Booking rescheduled"
        else:
            attachment = None
            guest_message = (
                f"Your new time has been sent to {context['host_name']} for approval. "
                "You'll get another email once they respond."
            )
            host_message = "A guest moved their booking. Open your calendar to accept or decline the new time."
            guest_heading = "Reschedule request received"
            host_heading = "Rescheduled booking needs your approval"

        email_sender.delay(
            f"Rescheduled: {context['title']}",
            guest_emails,
            STATUS_TEMPLATE,
            {
                **context,
                "heading": guest_heading,
                "message": guest_message,
                "when": guest_when,
                "manage_url": manage_url,
            },
            attachment,
            booking_id=str(event.id),
        )
        email_sender.delay(
            f"Rescheduled: {context['title']}",
            [host.email],
            STATUS_TEMPLATE,
            {
                **context,
                "heading": host_heading,
                "message": host_message,
                "when": host_when,
            },
            attachment,
        )
    except Exception:
        logger.exception("Failed to send booking rescheduled emails for %s", event.id)
        return False

    return True


def send_booking_reminder_emails(event: Event, start, end) -> bool:
    """Remind the guest and the host of a booking coming up. `start` and `end` are the
    occurrence being reminded about (UTC), which for a repeating booking is not the first one.
    Returns False when the emails could not be queued, so the caller can try again later."""
    from dashboard.tasks import email_sender

    try:
        host = event.user
        context = _booking_context(event)

        email_sender.delay(
            f"Reminder: {context['title']}",
            BookingInviteService.guest_emails(event),
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "Your booking is coming up",
                "message": f"A reminder of your booking with {context['host_name']}.",
                "when": _describe_window(start, end, event.timezone),
                "manage_url": BookingManageService.manage_url(event),
            },
            booking_id=str(event.id),
        )
        email_sender.delay(
            f"Reminder: {context['title']}",
            [host.email],
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "You have a booking coming up",
                "message": f"A reminder of your booking with {context['guest_emails']}.",
                "when": _describe_window(start, end, _host_timezone(event)),
            },
        )
    except Exception:
        logger.exception("Failed to queue booking reminder emails for %s", event.id)
        return False

    return True


def send_booking_thank_you_email(event: Event, start, end) -> bool:
    """Thank the guest after a meeting, with a link to book again. Guest only. `start` and `end`
    are the occurrence that just ended (UTC). Returns False when it could not be queued."""
    from dashboard.tasks import email_sender

    try:
        context = _booking_context(event)
        guests = BookingInviteService.guest_emails(event)
        email_sender.delay(
            f"Thanks for meeting with {context['host_name']}",
            guests,
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "Thank you!",
                "message": f"Thanks for meeting with {context['host_name']}. "
                "It was great to connect. If you'd like to book another time, use the link below.",
                "when": _describe_window(start, end, event.timezone),
                "cta_url": f"{settings.FRONTEND_BASE_URL}/meet/{event.user.public_id}"
                f"?calendar={event.calendar.public_id}",
                "cta_label": "Book another time",
            },
            booking_id=str(event.id),
        )
    except Exception:
        logger.exception("Failed to queue the thank-you email for %s", event.id)
        return False

    return True


def send_waitlist_opening_email(entry) -> bool:
    """Tell a waitlisted guest that a time has freed up, with a link to that day. Returns
    False when it could not be queued."""
    from dashboard.tasks import email_sender

    try:
        host_name = entry.host.name or entry.host.email
        link = f"{settings.FRONTEND_BASE_URL}/meet/{entry.host.public_id}?date={entry.date}"
        if entry.calendar:
            link += f"&calendar={entry.calendar.public_id}"
        email_sender.delay(
            f"A time opened up with {host_name}",
            [entry.email],
            STATUS_TEMPLATE,
            {
                "host_name": host_name,
                "host_email": entry.host.email,
                "title": f"Meeting with {host_name}",
                "heading": "A time opened up",
                "message": "You asked to hear if a time became free. It may not last.",
                "when": f"{entry.date:%A, %-d %B %Y} ({entry.timezone})",
                "cta_url": link,
                "cta_label": "Book a time",
            },
        )
    except Exception:
        logger.exception("Failed to queue the waitlist email for %s", entry.pk)
        return False

    return True


def send_review_request_email(event: Event, guest_email: str) -> bool:
    """Ask one guest how the meeting went. The link is theirs alone, so only one address
    gets it. Returns False when it could not be queued."""
    from dashboard.tasks import email_sender
    from event.services.review_service import ReviewService

    try:
        context = _booking_context(event)
        email_sender.delay(
            f"How was your meeting with {context['host_name']}?",
            [guest_email],
            STATUS_TEMPLATE,
            {
                **context,
                "note": "",
                "repeats": "",
                "heading": "How did it go?",
                "message": f"Leave {context['host_name']} a short review.",
                "when": _describe_when(event, event.timezone),
                "cta_url": ReviewService.review_url(event),
                "cta_label": "Write a review",
            },
            booking_id=str(event.id),
        )
    except Exception:
        logger.exception("Failed to queue the review request for %s", event.id)
        return False

    return True


def send_guest_unreachable_email(event: Event, addresses: list) -> bool:
    """Tell the host that the mail server refused a guest's address, so they can reach the
    guest another way. This email goes to the host only and carries no booking_id, so if it
    ever fails too it cannot set off another one."""
    from dashboard.tasks import email_sender

    try:
        context = _booking_context(event)
        email_sender.delay(
            f"Couldn't reach your guest: {context['title']}",
            [event.user.email],
            STATUS_TEMPLATE,
            {
                **context,
                "heading": "We couldn't reach your guest",
                "message": f"The mail server refused {', '.join(addresses)}, so the booking "
                "email never arrived. The address may have a typo or no longer exist. "
                "Contact your guest another way to confirm the booking.",
                "when": _describe_when(event, _host_timezone(event)),
            },
        )
    except Exception:
        logger.exception("Failed to tell the host about an unreachable guest for %s", event.id)
        return False

    return True


def _booking_context(event: Event) -> dict:
    host = event.user
    host_name = host.name or host.email

    return {
        "host_name": host_name,
        "host_email": host.email,
        "guest_emails": ", ".join(BookingInviteService.guest_emails(event)),
        "title": event.title or f"Meeting with {host_name}",
        "note": event.note,
        "repeats": _describe_repeat(event),
    }


def _host_timezone(event: Event) -> str:
    """The host reads the time in their own schedule's timezone, falling back to the one
    the guest booked in."""
    try:
        return ScheduleService.get_for_booking(event).timezone
    except ScheduleNotFoundError:
        return event.timezone


def _describe_when(event: Event, timezone_name: str) -> str:
    start, end = BookingInviteService.first_occurrence_window(event)
    return _describe_window(start, end, timezone_name)


def _describe_window(start, end, timezone_name: str) -> str:
    """"Tuesday, 8 January 2030, 10:00 – 10:30 (Europe/Lisbon)" for any start and end."""
    display_tz = ZoneInfo(timezone_name)
    start, end = start.astimezone(display_tz), end.astimezone(display_tz)

    if start.date() == end.date():
        span = f"{start:%A, %-d %B %Y}, {start:%H:%M} – {end:%H:%M}"
    else:
        span = f"{start:%A, %-d %B %Y %H:%M} – {end:%A, %-d %B %Y %H:%M}"

    return f"{span} ({timezone_name})"


def _describe_repeat(event: Event) -> str:
    days = BookingInviteService.recurring_days(event)
    if not days:
        return ""

    day_names = RecurrenceTypes.options()
    if len(days) == 7:
        label = "Every day"
    else:
        label = ", ".join(day_names[str(day)].replace("Every ", "") for day in days)
        label = f"Every {label}"

    return f"{label} until {event.end_recur:%-d %B %Y}"
