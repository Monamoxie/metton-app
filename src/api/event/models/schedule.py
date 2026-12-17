from django.db import models

from core import settings


class Schedule(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="schedules"
    )
    # The calendar these working hours belong to; the user's default one unless said otherwise
    calendar = models.ForeignKey(
        "event.Calendar", on_delete=models.CASCADE, related_name="schedules"
    )
    name = models.CharField(max_length=100, default="Working Hours")
    timezone = models.CharField(max_length=100, default="UTC")
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "event_schedules"

    def save(self, *args, **kwargs):
        if self.calendar_id is None:
            from event.models.calendar import Calendar

            self.calendar = Calendar.objects.default_for(self.user)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, "calendar"}
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user} - {self.name}"
