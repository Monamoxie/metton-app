from django.db import transaction
from typing import TYPE_CHECKING

from django.db.models import QuerySet

from identity.models import User
from workspace.exceptions import MembershipNotFoundError
from workspace.models import Workspace
from workspace.models import WorkspaceMembership
from workspace.models.workspace_role import WorkspaceRole

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractBaseUser, AnonymousUser


class WorkspaceMembershipService:
    @staticmethod
    def add_member(
        workspace: Workspace, user: User, role_name: str, invited_by: User
    ) -> WorkspaceMembership:
        role = WorkspaceRole.objects.get(name=role_name)
        return WorkspaceMembership.objects.create(
            workspace=workspace, user=user, role=role, invited_by=invited_by
        )

    @staticmethod
    def get_workspace(workspace: Workspace, user: "User | AbstractBaseUser | AnonymousUser") -> WorkspaceMembership | None:
        if not hasattr(user, 'is_authenticated') or not user.is_authenticated:
            return None

        return (
            WorkspaceMembership.objects.filter(workspace=workspace, user=user)
            .select_related("role")
            .first()
        )

    @staticmethod
    def get_workspace_membership_by_email(
        workspace: Workspace, email: str
    ) -> WorkspaceMembership | None:
        return WorkspaceMembership.objects.filter(
            workspace=workspace, user__email__iexact=email
        ).first()

    @staticmethod
    def get_by_user_public_id(workspace: Workspace, public_id: str) -> WorkspaceMembership:
        try:
            return WorkspaceMembership.objects.select_related("user", "role").get(
                workspace=workspace, user__public_id=public_id
            )
        except WorkspaceMembership.DoesNotExist:
            raise MembershipNotFoundError()

    @staticmethod
    def get_members_for_workspace(workspace: Workspace) -> QuerySet:
        return WorkspaceMembership.objects.filter(
            workspace=workspace
        ).select_related("user", "role")

    @staticmethod
    def is_member(workspace: Workspace, user: "User | AbstractBaseUser | AnonymousUser") -> bool:
        if not hasattr(user, 'is_authenticated') or not user.is_authenticated:
            return False

        return WorkspaceMembership.objects.filter(
            workspace=workspace, user=user
        ).exists()

    @staticmethod
    def has_role(workspace: Workspace, user: "User | AbstractBaseUser | AnonymousUser", role_name: str) -> bool:
        if not hasattr(user, 'is_authenticated') or not user.is_authenticated:
            return False

        return WorkspaceMembership.objects.filter(
            workspace=workspace, user=user, role__name=role_name
        ).exists()

    @staticmethod
    def has_any_role(
        workspace: Workspace,
        user: "User | AbstractBaseUser | AnonymousUser",
        role_names: set,
    ) -> bool:
        if not hasattr(user, 'is_authenticated') or not user.is_authenticated:
            return False

        return WorkspaceMembership.objects.filter(
            workspace=workspace, user=user, role__name__in=role_names
        ).exists()

    @staticmethod
    def has_system_role(workspace: Workspace, user: User) -> bool:
        return WorkspaceMembership.objects.filter(
            workspace=workspace, user=user, role__is_system=True
        ).exists()

    @staticmethod
    @transaction.atomic
    def change_role(
        membership: WorkspaceMembership, new_role_name: str, actor=None
    ) -> WorkspaceMembership:
        from workspace.enums import AuditAction
        from workspace.services.audit_service import AuditService

        old_role_name = membership.role.name
        membership.role = WorkspaceRole.objects.get(name=new_role_name)
        membership.save(update_fields=["role", "updated_at"])
        AuditService.record(
            membership.workspace,
            actor,
            AuditAction.MEMBER_ROLE_CHANGED,
            target=membership.user,
            target_label=membership.user.email,
            old_role=old_role_name,
            new_role=new_role_name,
        )
        return membership

    @staticmethod
    def remove_member(workspace: Workspace, user: User) -> None:
        WorkspaceMembership.objects.filter(workspace=workspace, user=user).delete()
