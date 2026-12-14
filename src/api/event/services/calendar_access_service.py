from event.enums import CalendarKind
from event.models import Calendar
from workspace.enums import WorkspaceRoleName
from workspace.services import WorkspaceMembershipService


class CalendarAccessService:
    """Who may see and change a calendar. A personal calendar is for its owner alone. A team
    calendar follows workspace roles: any member can see it, Owner/Admin/Manager can change
    it. Per-calendar grants for team calendars come later (METTON-492)."""

    MANAGER_ROLES = {
        WorkspaceRoleName.OWNER.value,
        WorkspaceRoleName.ADMIN.value,
        WorkspaceRoleName.MANAGER.value,
    }

    @staticmethod
    def can_view(calendar: Calendar, user) -> bool:
        if not getattr(user, "is_authenticated", False):
            return False
        if calendar.kind == CalendarKind.PERSONAL.value:
            return calendar.owner_id == user.id
        return WorkspaceMembershipService.is_member(calendar.workspace, user)

    @staticmethod
    def can_manage(calendar: Calendar, user) -> bool:
        if not getattr(user, "is_authenticated", False):
            return False
        if calendar.kind == CalendarKind.PERSONAL.value:
            return calendar.owner_id == user.id
        return WorkspaceMembershipService.has_any_role(
            calendar.workspace, user, CalendarAccessService.MANAGER_ROLES
        )

    @staticmethod
    def can_create_team_calendar(workspace, user) -> bool:
        return WorkspaceMembershipService.has_any_role(
            workspace, user, CalendarAccessService.MANAGER_ROLES
        )

    @staticmethod
    def visible_to(user):
        """Every calendar the user can see: their own plus those of workspaces they belong to."""
        from django.db.models import Q

        if not getattr(user, "is_authenticated", False):
            return Calendar.objects.none()
        return Calendar.objects.filter(
            Q(owner=user) | Q(workspace__memberships__user=user)
        ).distinct()
