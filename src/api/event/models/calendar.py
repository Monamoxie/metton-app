import uuid

from django.db import models
from django.db.models import Q

from core import settings
from event.enums import CalendarKind, CalendarLanguage


class CalendarManager(models.Manager):
    def default_for(self, user) -> "Calendar":
        """The user's default personal calendar, created on first use. Every user has one,
        so a booking or schedule never has to exist without a calendar."""
        calendar, _ = self.get_or_create(
            owner=user,
            is_default=True,
            defaults={"name": "My calendar", "kind": CalendarKind.PERSONAL.value},
        )
        return calendar


class Calendar(models.Model):
    """A named calendar. Personal ones have an owner; team ones belong to a workspace.
    Bookings and schedules attach to a calendar in later work (METTON-506); this model
    only says who a calendar is and who may use it."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=100)
    kind = models.CharField(
        choices=CalendarKind.options(), default=CalendarKind.PERSONAL.value, max_length=10
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="calendars",
    )
    workspace = models.ForeignKey(
        "workspace.Workspace",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="calendars",
    )
    timezone = models.CharField(max_length=100, default="UTC")
    language = models.CharField(
        choices=CalendarLanguage.options(), default=CalendarLanguage.EN.value, max_length=5
    )
    # Gaps kept free around each booking on this calendar. Applied to availability once
    # bookings attach to calendars (METTON-506); until then the schedule's buffers rule.
    buffer_before_minutes = models.PositiveSmallIntegerField(default=0)
    buffer_after_minutes = models.PositiveSmallIntegerField(default=0)
    is_default = models.BooleanField(default=False)
    # Team calendars only. When true, workspace members don't see the calendar unless they
    # are on its access list; workspace Owner and Admin always do, so it can't be locked out.
    is_restricted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CalendarManager()

    class Meta:
        db_table = "event_calendars"
        constraints = [
            # A personal calendar has an owner and no workspace; a team calendar the reverse
            models.CheckConstraint(
                condition=(
                    Q(kind=CalendarKind.PERSONAL.value, owner__isnull=False, workspace__isnull=True)
                    | Q(kind=CalendarKind.TEAM.value, owner__isnull=True, workspace__isnull=False)
                ),
                name="calendar_kind_matches_owner",
            ),
            models.CheckConstraint(
                condition=Q(is_restricted=False) | Q(kind=CalendarKind.TEAM.value),
                name="calendar_only_team_restricted",
            ),
            models.UniqueConstraint(
                fields=["owner"],
                condition=Q(is_default=True, owner__isnull=False),
                name="calendar_one_default_per_owner",
            ),
            models.UniqueConstraint(
                fields=["workspace"],
                condition=Q(is_default=True, workspace__isnull=False),
                name="calendar_one_default_per_workspace",
            ),
        ]

    def __str__(self):
        return self.name
