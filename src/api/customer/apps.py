from django.apps import AppConfig


class CustomerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "customer"

    def ready(self):
        import customer.receivers.attachment_file_receivers  # noqa: F401
        import customer.receivers.booking_contact_receivers  # noqa: F401
