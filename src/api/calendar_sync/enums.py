from django.db import models


class CalendarProvider(models.TextChoices):
    GOOGLE = "google", "Google Calendar"
