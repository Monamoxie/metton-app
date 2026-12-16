from enum import Enum


class WorkspaceRoleName(Enum):
    OWNER = "Owner"
    ADMIN = "Admin"
    MANAGER = "Manager"
    MEMBER = "Member"
    VIEWER = "Viewer"

    @classmethod
    def options(cls):
        return [(key.value, key.value.title()) for key in cls]

    @classmethod
    def assignable(cls):
        """Roles that can be granted via invite or role-change — everything but Owner."""
        return {cls.ADMIN.value, cls.MANAGER.value, cls.MEMBER.value, cls.VIEWER.value}


class TeamMembershipRoleName(Enum):
    LEAD = "lead"
    MEMBER = "member"


class WorkspaceInvitationStatus(Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"

    @classmethod
    def options(cls):
        return [(key.value, key.value.title()) for key in cls]


class AuditAction(Enum):
    """What happened, as `<thing>.<what>`. Stored as text so old entries stay readable
    when a value is later renamed or retired."""

    MEMBER_ROLE_CHANGED = "member.role_changed"
    CALENDAR_CREATED = "calendar.created"
    CALENDAR_UPDATED = "calendar.updated"
    CALENDAR_DELETED = "calendar.deleted"
    CALENDAR_RESTRICTION_CHANGED = "calendar.restriction_changed"
    CALENDAR_ACCESS_GRANTED = "calendar.access_granted"
    CALENDAR_ACCESS_REVOKED = "calendar.access_revoked"

    @classmethod
    def values(cls):
        return {action.value for action in cls}
