from django.db.models import QuerySet

from event.enums import CalendarKind
from event.exceptions import CalendarMemberNotFoundError, CalendarNotTeamError
from event.models import Calendar, CalendarMember
from workspace.services import WorkspaceMembershipService


class CalendarMemberService:
    """A team calendar's access list. Only people who already belong to the calendar's
    workspace can be listed; who may change the list is CalendarAccessService's call."""

    @staticmethod
    def list_for(calendar: Calendar) -> QuerySet:
        return CalendarMember.objects.filter(calendar=calendar).select_related("user").order_by("user__name", "id")

    @staticmethod
    def set_access(calendar: Calendar, user_public_id: str, level: str) -> CalendarMember:
        """Add the person, or change their level if they are already listed.
        Raises MembershipNotFoundError if they are not in the workspace."""
        if calendar.kind != CalendarKind.TEAM.value:
            raise CalendarNotTeamError()
        membership = WorkspaceMembershipService.get_by_user_public_id(
            calendar.workspace, user_public_id
        )
        member, _ = CalendarMember.objects.update_or_create(
            calendar=calendar, user=membership.user, defaults={"level": level}
        )
        return member

    @staticmethod
    def remove(calendar: Calendar, user_public_id: str) -> None:
        deleted, _ = CalendarMember.objects.filter(
            calendar=calendar, user__public_id=user_public_id
        ).delete()
        if not deleted:
            raise CalendarMemberNotFoundError()
