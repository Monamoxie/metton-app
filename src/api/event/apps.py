from django.apps import AppConfig


class EventConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'event'

    def ready(self):
        import event.receivers.booking_email_receivers  # noqa: F401
        import event.receivers.waitlist_receivers  # noqa: F401
