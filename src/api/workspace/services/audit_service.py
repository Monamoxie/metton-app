from typing import Optional

from django.db.models import QuerySet

from workspace.enums import AuditAction
from workspace.models import AuditLog, Workspace


class AuditService:
    """Writes and reads a workspace's audit trail. Call `record` from the service that
    makes the change, inside the same transaction, so the entry exists exactly when the
    change does."""

    DEFAULT_PAGE_SIZE = 50
    MAX_PAGE_SIZE = 100

    @staticmethod
    def record(
        workspace: Workspace,
        actor,
        action: AuditAction,
        target=None,
        target_type: str = "",
        target_label: str = "",
        **metadata,
    ) -> AuditLog:
        """`target` is any model instance with a pk; its type and id are stored as text.
        `metadata` holds the details (old and new value, level, ...) and must be JSON-safe."""
        signed_in = bool(getattr(actor, "is_authenticated", False))
        return AuditLog.objects.create(
            workspace=workspace,
            actor=actor if signed_in else None,
            actor_email=getattr(actor, "email", "") if signed_in else "",
            action=action.value,
            target_type=target_type or (type(target).__name__.lower() if target is not None else ""),
            target_id=AuditService._target_id(target),
            target_label=target_label[:190],
            metadata=metadata,
        )

    @staticmethod
    def _target_id(target) -> str:
        if target is None:
            return ""
        # Prefer the public id the API shows over the database key
        return str(getattr(target, "public_id", None) or target.pk or "")

    @staticmethod
    def list_for(
        workspace: Workspace,
        action: Optional[str] = None,
        before_id: Optional[int] = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> QuerySet:
        """Newest first. Page by passing the last id you got as `before_id`."""
        limit = max(1, min(limit, AuditService.MAX_PAGE_SIZE))
        entries = AuditLog.objects.filter(workspace=workspace)
        if action:
            entries = entries.filter(action=action)
        if before_id:
            entries = entries.filter(id__lt=before_id)
        return entries[:limit]
