from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.serializers.event_type_serializer import EventTypeSerializer
from event.services.event_type_service import EventTypeService


class EventTypeDetailView(APIView):
    """PATCH, DELETE /api/v1/event/types/<id>/ -> the owner only. Bookings already made
    stay when a type is deleted."""

    permission_classes = [IsAuthenticated]

    def _find(self, request, type_id):
        return EventTypeService.list_for(request.user).filter(pk=type_id).first()

    def _not_found(self):
        return Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data="Event type")},
            status=status.HTTP_404_NOT_FOUND,
        )

    def patch(self, request, type_id):
        event_type = self._find(request, type_id)
        if event_type is None:
            return self._not_found()

        serializer = EventTypeSerializer(event_type, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        serializer.save()

        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Event type"),
                "event_type": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, type_id):
        event_type = self._find(request, type_id)
        if event_type is None:
            return self._not_found()
        event_type.delete()

        return Response({"_message": "Event type deleted."}, status=status.HTTP_200_OK)
