from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from workspace.enums import AuditAction
from workspace.exceptions import WorkspaceNotFoundError
from workspace.policies.workspace_policy import CanUpdateWorkspace
from workspace.serializers.audit_log_serializer import AuditLogQuerySerializer, AuditLogSerializer
from workspace.services import AuditService, WorkspaceService


class AuditLogView(APIView):
    """
    GET /api/v1/workspace/<slug>/audit-logs/?action=&limit=&before=
    -> the workspace's audit trail, newest first. Owner and Admin only.

    Page by sending the last returned id as `before`; `next_before` is that id, or null
    on the last page. `action` filters to one value, e.g. calendar.deleted.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        try:
            workspace = WorkspaceService.get_by_slug(slug, request.user)
        except WorkspaceNotFoundError:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Workspace")},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not CanUpdateWorkspace().has_object_permission(request, self, workspace):
            return Response(
                {"_message": MessageBag.ACTION_NOT_ALLOWED}, status=status.HTTP_403_FORBIDDEN
            )

        query = AuditLogQuerySerializer(data=request.query_params)
        if not query.is_valid():
            return Response(query.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        params = query.validated_data
        if params.get("action") and params["action"] not in AuditAction.values():
            return Response(
                {"_message": MessageBag.DATA_IS_INVALID.format(data="action")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        entries = list(
            AuditService.list_for(
                workspace,
                action=params.get("action"),
                before_id=params.get("before"),
                limit=params["limit"],
            ).select_related("actor")
        )
        return Response(
            {
                "_message": MessageBag.DATA_RETURNED_SUCCESSFULLY,
                "entries": AuditLogSerializer(entries, many=True).data,
                "next_before": entries[-1].id if len(entries) == params["limit"] else None,
            }
        )
