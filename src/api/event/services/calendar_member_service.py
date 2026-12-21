from django.db.models import QuerySet

from event.enums import CalendarKind
from event.exceptions import (
    CalendarMemberNotFoundError,
    CalendarOwnerAccessError,
    CalendarUserNotFoundError,
)
from django.db import transaction

from event.models import Calendar, CalendarMember
from workspace.enums import AuditAction
from identity.models.user import User
from workspace.services import AuditService, WorkspaceMembershipService


class CalendarMemberService:
    """A team calendar's access list. Only people who already belong to the calendar's
    workspace can be listed; who may change the list is CalendarAccessService's call."""

    @staticmethod
    def list_for(calendar: Calendar) -> QuerySet:
        return CalendarMember.objects.filter(calendar=calendar).select_related("user").order_by("user__name", "id")

    @staticmethod
    @transaction.atomic
    def set_access(calendar: Calendar, user_public_id: str, level: str, actor=None) -> CalendarMember:
        """Add the person, or change their level if they are already listed.
        A team calendar's list takes workspace members only (MembershipNotFoundError
        otherwise). A personal calendar can be lent to anyone with an account
        (CalendarUserNotFoundError otherwise), but not to its own owner."""
        if calendar.kind == CalendarKind.TEAM.value:
            user = WorkspaceMembershipService.get_by_user_public_id(
                calendar.workspace, user_public_id
            ).user
        else:
            user = User.objects.filter(public_id=user_public_id).first()
            if user is None:
                raise CalendarUserNotFoundError()
            if user.pk == calendar.owner_id:
                raise CalendarOwnerAccessError()
        member, _ = CalendarMember.objects.update_or_create(
            calendar=calendar, user=user, defaults={"level": level}
        )
        CalendarMemberService._audit(
            calendar, actor, AuditAction.CALENDAR_ACCESS_GRANTED, person=user.email, level=level
        )
        return member

    @staticmethod
    @transaction.atomic
    def remove(calendar: Calendar, user_public_id: str, actor=None) -> None:
        member = (
            CalendarMember.objects.filter(calendar=calendar, user__public_id=user_public_id)
            .select_related("user")
            .first()
        )
        if member is None:
            raise CalendarMemberNotFoundError()
        member.delete()
        CalendarMemberService._audit(
            calendar, actor, AuditAction.CALENDAR_ACCESS_REVOKED, person=member.user.email
        )

    @staticmethod
    def _audit(calendar: Calendar, actor, action: AuditAction, **metadata) -> None:
        """Personal calendars have no workspace to report to, so only team ones are logged."""
        if calendar.workspace_id:
            AuditService.record(
                calendar.workspace, actor, action, target=calendar, target_label=calendar.name, **metadata
            )
