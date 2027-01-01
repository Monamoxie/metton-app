from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import EventTypeLimitReachedError
from event.serializers.event_type_serializer import EventTypeSerializer
from event.services.event_type_service import EventTypeService


class EventTypeView(APIView):
    """GET, POST /api/v1/event/types/ -> the requester's event types."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        event_types = EventTypeService.list_for(request.user)
        return Response(
            {"event_types": EventTypeSerializer(event_types, many=True).data},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = EventTypeSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        try:
            event_type = EventTypeService.create(request.user, serializer.validated_data)
        except EventTypeLimitReachedError:
            return Response(
                {"_message": "You've reached the limit of event types."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Event type"),
                "event_type": EventTypeSerializer(event_type).data,
            },
            status=status.HTTP_201_CREATED,
        )
