import django.dispatch

# Booking lifecycle events. Each is sent once the booking's transaction has committed,
# so a receiver never sees a booking that was rolled back.
# providing_args: booking (Event)

# A guest's booking was saved: pending if the host must approve it, otherwise confirmed.
booking_created = django.dispatch.Signal()

# The host accepted a pending booking.
booking_accepted = django.dispatch.Signal()

# A pending booking was declined. Extra kwarg time_taken=True when it was declined because
# the host accepted another request for that time.
booking_declined = django.dispatch.Signal()

# A booking was called off. Extra kwargs: cancelled_by ("host" or "guest") and
# previous_status (the status it had, so receivers know whether an invite was ever sent).
booking_cancelled = django.dispatch.Signal()

# A guest or host moved a one-off booking to a new time. The booking already holds the
# new time; if the host requires approval its status is back to pending.
booking_rescheduled = django.dispatch.Signal()
