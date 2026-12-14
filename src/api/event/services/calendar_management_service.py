from typing import Optional

from django.db import transaction
from django.db.models import QuerySet

from event.enums import CalendarKind
from event.exceptions import CalendarDefaultError, CalendarWorkspaceError
from event.models import Calendar
from event.services.calendar_access_service import CalendarAccessService
from workspace.models import Workspace


class CalendarManagementService:
    """Create, change and delete calendars. Who may do so is decided by
    CalendarAccessService; this class keeps the rules about the calendars themselves,
    chiefly that there is at most one default per owner or workspace."""

    @staticmethod
    def list_for(user) -> QuerySet:
        return CalendarAccessService.visible_to(user).select_related("workspace").order_by(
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
    ) -> Calendar:
        workspace = None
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

        return Calendar.objects.create(
            name=name,
            kind=kind,
            owner=None if workspace else user,
            workspace=workspace,
            timezone=timezone,
            is_default=is_default,
        )

    @staticmethod
    @transaction.atomic
    def update(calendar: Calendar, **fields) -> Calendar:
        """Rename, change timezone, or make this the default. A default can't be
        un-defaulted directly: make another calendar the default instead."""
        for field in ("name", "timezone"):
            if field in fields:
                setattr(calendar, field, fields[field])
        if fields.get("is_default") and not calendar.is_default:
            Calendar.objects.filter(**CalendarManagementService._scope(calendar), is_default=True).update(
                is_default=False
            )
            calendar.is_default = True
        calendar.save()
        return calendar

    @staticmethod
    def delete(calendar: Calendar) -> None:
        if calendar.is_default:
            raise CalendarDefaultError()
        calendar.delete()

    @staticmethod
    def _scope(calendar: Calendar) -> dict:
        return {"workspace_id": calendar.workspace_id} if calendar.workspace_id else {"owner_id": calendar.owner_id}
