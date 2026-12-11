import django.dispatch

# Booking lifecycle events. Each is sent once the booking's transaction has committed,
# so a receiver never sees a booking that was rolled back.
# providing_args: booking (Event)

# A guest's booking was saved: pending if the host must approve it, otherwise confirmed.
booking_created = django.dispatch.Signal()

# The host accepted a pending booking.
booking_accepted = django.dispatch.Signal()

# The host declined a pending booking.
booking_declined = django.dispatch.Signal()
