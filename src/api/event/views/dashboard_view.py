from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from event.services.dashboard_service import DashboardService


class DashboardView(APIView):
    """GET /api/v1/event/dashboard/ -> the requester's booking numbers."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(DashboardService.stats(request.user), status=status.HTTP_200_OK)
