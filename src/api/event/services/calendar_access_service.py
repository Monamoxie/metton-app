from django.db.models import Q

from event.enums import CalendarAccessLevel, CalendarKind
from event.models import Calendar, CalendarMember
from identity.models.user import User
from workspace.enums import WorkspaceRoleName
from workspace.models import WorkspaceMembership
from workspace.services import WorkspaceMembershipService


class CalendarAccessService:
    """Who may see and change a calendar.

    A personal calendar is its owner's; they may lend it to others through the access list
    (an executive's assistant, say) as viewers or editors. A team calendar combines two things:
    - the workspace role: Owner and Admin always have full access; Manager can change an
      open calendar; any member can view one that is not restricted;
    - the calendar's own access list (CalendarMember): a listed person can view, or edit
      when their level is EDIT, whatever their role. On a restricted calendar the list is
      the only way in for everyone but Owner and Admin.
    """

    ADMIN_ROLES = {WorkspaceRoleName.OWNER.value, WorkspaceRoleName.ADMIN.value}
    MANAGER_ROLES = ADMIN_ROLES | {WorkspaceRoleName.MANAGER.value}

    @staticmethod
    def _signed_in(user) -> bool:
        return bool(getattr(user, "is_authenticated", False))

    @staticmethod
    def _listed_level(calendar: Calendar, user):
        return (
            CalendarMember.objects.filter(calendar=calendar, user=user)
            .values_list("level", flat=True)
            .first()
        )

    @staticmethod
    def can_view(calendar: Calendar, user) -> bool:
        if not CalendarAccessService._signed_in(user):
            return False
        if calendar.kind == CalendarKind.PERSONAL.value:
            return calendar.owner_id == user.id or bool(
                CalendarAccessService._listed_level(calendar, user)
            )
        if WorkspaceMembershipService.has_any_role(
            calendar.workspace, user, CalendarAccessService.ADMIN_ROLES
        ):
            return True
        if CalendarAccessService._listed_level(calendar, user):
            return True
        return not calendar.is_restricted and WorkspaceMembershipService.is_member(
            calendar.workspace, user
        )

    @staticmethod
    def can_manage(calendar: Calendar, user) -> bool:
        """Change the calendar's name, timezone, language, buffers or default."""
        if not CalendarAccessService._signed_in(user):
            return False
        if calendar.kind == CalendarKind.PERSONAL.value:
            return (
                calendar.owner_id == user.id
                or CalendarAccessService._listed_level(calendar, user)
                == CalendarAccessLevel.EDIT.value
            )
        if WorkspaceMembershipService.has_any_role(
            calendar.workspace, user, CalendarAccessService.ADMIN_ROLES
        ):
            return True
        if CalendarAccessService._listed_level(calendar, user) == CalendarAccessLevel.EDIT.value:
            return True
        return not calendar.is_restricted and WorkspaceMembershipService.has_any_role(
            calendar.workspace, user, CalendarAccessService.MANAGER_ROLES
        )

    @staticmethod
    def can_manage_access(calendar: Calendar, user) -> bool:
        """Change who is on the access list, or restrict the calendar. The owner of a
        personal calendar; Owner and Admin of a team's. Never a delegate or editor, so
        nobody can hand out access they were only lent."""
        if not CalendarAccessService._signed_in(user):
            return False
        if calendar.kind == CalendarKind.PERSONAL.value:
            return calendar.owner_id == user.id
        return WorkspaceMembershipService.has_any_role(
            calendar.workspace, user, CalendarAccessService.ADMIN_ROLES
        )

    @staticmethod
    def can_administer(calendar: Calendar, user) -> bool:
        """Delete the calendar or make it the default. On a personal calendar that stays
        with the owner, even when an assistant may edit it; on a team's it is can_manage."""
        if calendar.kind == CalendarKind.PERSONAL.value:
            return CalendarAccessService._signed_in(user) and calendar.owner_id == user.id
        return CalendarAccessService.can_manage(calendar, user)

    @staticmethod
    def can_create_team_calendar(workspace, user) -> bool:
        return WorkspaceMembershipService.has_any_role(
            workspace, user, CalendarAccessService.MANAGER_ROLES
        )

    @staticmethod
    def visible_to(user):
        """Every calendar the user can see, by the same rules as can_view."""
        if not CalendarAccessService._signed_in(user):
            return Calendar.objects.none()
        memberships = WorkspaceMembership.objects.filter(user=user)
        admin_workspaces = memberships.filter(
            role__name__in=CalendarAccessService.ADMIN_ROLES
        ).values("workspace_id")
        member_workspaces = memberships.values("workspace_id")
        listed = CalendarMember.objects.filter(user=user).values("calendar_id")
        return Calendar.objects.filter(
            Q(owner=user)
            | Q(workspace_id__in=admin_workspaces)
            | Q(workspace_id__in=member_workspaces, is_restricted=False)
            | Q(pk__in=listed)
        )

    @staticmethod
    def viewers(calendar: Calendar):
        """The people who can see a team calendar, by the same rules as can_view: Owner and
        Admin always, anyone on the access list, and every workspace member unless the
        calendar is restricted."""
        if calendar.kind != CalendarKind.TEAM.value:
            return User.objects.none()
        memberships = WorkspaceMembership.objects.filter(workspace=calendar.workspace)
        if not calendar.is_restricted:
            people = memberships.values("user_id")
        else:
            people = memberships.filter(
                role__name__in=CalendarAccessService.ADMIN_ROLES
            ).values("user_id")
        listed = CalendarMember.objects.filter(calendar=calendar).values("user_id")
        return User.objects.filter(Q(pk__in=people) | Q(pk__in=listed)).order_by("name", "id")
