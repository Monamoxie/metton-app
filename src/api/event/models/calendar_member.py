from django.db import models

from core import settings
from event.enums import CalendarAccessLevel
from event.models.calendar import Calendar


class CalendarMember(models.Model):
    """One entry in a calendar's access list: this person may view or edit it. On a team
    calendar that applies whatever their workspace role says; on a personal calendar it is
    how the owner lends it out (an assistant, say)."""

    calendar = models.ForeignKey(Calendar, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_memberships"
    )
    level = models.CharField(
        choices=CalendarAccessLevel.options(), default=CalendarAccessLevel.VIEW.value, max_length=10
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "event_calendar_members"
        constraints = [
            models.UniqueConstraint(fields=["calendar", "user"], name="calendar_member_unique")
        ]

    def __str__(self):
        return f"{self.user} on {self.calendar}: {self.level}"
