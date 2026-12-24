from typing import Optional

from django.db import transaction
from django.db.models import QuerySet

from event.enums import CalendarKind
from event.exceptions import (
    CalendarDefaultError,
    CalendarInUseError,
    CalendarLimitReachedError,
    CalendarNotTeamError,
    CalendarWorkspaceError,
)
from event.models import Calendar
from event.services.calendar_access_service import CalendarAccessService
from workspace.enums import AuditAction
from workspace.models import Workspace
from workspace.services import AuditService


class CalendarManagementService:
    """Create, change and delete calendars. Who may do so is decided by
    CalendarAccessService; this class keeps the rules about the calendars themselves,
    chiefly that there is at most one default per owner or workspace."""

    SETTINGS = ("timezone", "language", "buffer_before_minutes", "buffer_after_minutes")

    # How many personal calendars one person may own on the free plan. Team calendars
    # belong to a workspace and are not counted.
    FREE_PERSONAL_CALENDARS = 2

    @classmethod
    def max_personal_calendars(cls, user) -> int:
        """The most personal calendars this person may own. One place to change when a paid
        plan with more (or unlimited) calendars arrives: look at the user's plan here."""
        return cls.FREE_PERSONAL_CALENDARS

    @staticmethod
    def list_for(user) -> QuerySet:
        return CalendarAccessService.visible_to(user).select_related("workspace", "owner").order_by(
            "-is_default", "name", "id"
        )

    @staticmethod
    def get_for(user, public_id) -> Optional[Calendar]:
        """A calendar the user can see, or None. A calendar they can't see looks missing."""
        return CalendarManagementService.list_for(user).filter(public_id=public_id).first()

    @staticmethod
    @transaction.atomic
    def create(
        user,
        name: str,
        kind: str = CalendarKind.PERSONAL.value,
        workspace_slug: Optional[str] = None,
        timezone: str = "UTC",
        is_default: bool = False,
        **settings,
    ) -> Calendar:
        """`settings` may carry language, buffer_before_minutes and buffer_after_minutes.
        Raises CalendarLimitReachedError when a personal calendar would pass the person's limit."""
        workspace = None
        if kind == CalendarKind.PERSONAL.value:
            # Lock the person's row so two requests at once can't both squeeze past the limit
            type(user).objects.select_for_update().get(pk=user.pk)
            limit = CalendarManagementService.max_personal_calendars(user)
            if Calendar.objects.filter(owner=user, kind=CalendarKind.PERSONAL.value).count() >= limit:
                raise CalendarLimitReachedError(limit)
        if kind == CalendarKind.TEAM.value:
            workspace = Workspace.objects.filter(slug=workspace_slug).first()
            # Same answer for "no such workspace" and "not yours", so slugs can't be probed
            if workspace is None or not CalendarAccessService.can_create_team_calendar(workspace, user):
                raise CalendarWorkspaceError()

        scope = {"workspace": workspace} if workspace else {"owner": user}
        # A scope's first calendar is always its default
        is_default = is_default or not Calendar.objects.filter(**scope).exists()
        if is_default:
            Calendar.objects.filter(**scope, is_default=True).update(is_default=False)

        calendar = Calendar.objects.create(
            name=name,
            kind=kind,
            owner=None if workspace else user,
            workspace=workspace,
            timezone=timezone,
            is_default=is_default,
            **{key: value for key, value in settings.items() if key in CalendarManagementService.SETTINGS},
        )
        CalendarManagementService._audit(calendar, user, AuditAction.CALENDAR_CREATED)
        return calendar

    @staticmethod
    @transaction.atomic
    def update(calendar: Calendar, actor=None, **fields) -> Calendar:
        """Rename, change settings (timezone, language, buffers), or make this the default. A default can't be
        un-defaulted directly: make another calendar the default instead."""
        before = {
            field: getattr(calendar, field)
            for field in ("name", "is_default", "is_restricted", *CalendarManagementService.SETTINGS)
        }
        for field in ("name", *CalendarManagementService.SETTINGS):
            if field in fields:
                setattr(calendar, field, fields[field])
        if fields.get("is_restricted"):
            if calendar.kind != CalendarKind.TEAM.value:
                raise CalendarNotTeamError()
        if "is_restricted" in fields:
            calendar.is_restricted = fields["is_restricted"]
        if fields.get("is_default") and not calendar.is_default:
            Calendar.objects.filter(**CalendarManagementService._scope(calendar), is_default=True).update(
                is_default=False
            )
            calendar.is_default = True
        calendar.save()

        changes = {
            field: [old, getattr(calendar, field)]
            for field, old in before.items()
            if getattr(calendar, field) != old
        }
        if "is_restricted" in changes:
            CalendarManagementService._audit(
                calendar, actor, AuditAction.CALENDAR_RESTRICTION_CHANGED, restricted=calendar.is_restricted
            )
            del changes["is_restricted"]
        if changes:
            CalendarManagementService._audit(calendar, actor, AuditAction.CALENDAR_UPDATED, changes=changes)
        return calendar

    @staticmethod
    @transaction.atomic
    def delete(calendar: Calendar, actor=None) -> None:
        if calendar.is_default:
            raise CalendarDefaultError()
        if calendar.bookings.exists():
            raise CalendarInUseError()
        CalendarManagementService._audit(calendar, actor, AuditAction.CALENDAR_DELETED)
        calendar.delete()

    @staticmethod
    def _audit(calendar: Calendar, actor, action: AuditAction, **metadata) -> None:
        """Personal calendars have no workspace to report to, so only team calendars are logged."""
        if calendar.workspace_id:
            AuditService.record(
                calendar.workspace, actor, action, target=calendar, target_label=calendar.name, **metadata
            )

    @staticmethod
    def _scope(calendar: Calendar) -> dict:
        return {"workspace_id": calendar.workspace_id} if calendar.workspace_id else {"owner_id": calendar.owner_id}
