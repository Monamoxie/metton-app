from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from widget.exceptions import InvalidWidgetCalendarError, WidgetKeyLimitError
from widget.serializers import WidgetKeyInputSerializer, WidgetKeySerializer
from widget.services import WidgetKeyService
from widget.services.widget_key_service import MAX_ACTIVE_KEYS


class WidgetKeyListView(APIView):
    """
    GET  /api/v1/widget/keys/ -> the signed-in host's active widget keys.
    POST /api/v1/widget/keys/ -> make a new one: {name, allowed_origins?, options?}.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        keys = WidgetKeyService.active_for(request.user)
        return Response({"keys": WidgetKeySerializer(keys, many=True).data})

    def post(self, request):
        serializer = WidgetKeyInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        try:
            widget_key = WidgetKeyService.create(request.user, serializer.validated_data)
        except WidgetKeyLimitError:
            return Response(
                {"_message": MessageBag.WIDGET_KEY_LIMIT_REACHED.format(limit=MAX_ACTIVE_KEYS)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except InvalidWidgetCalendarError:
            return Response(
                {"_message": MessageBag.WIDGET_CALENDAR_NOT_YOURS},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Widget key"),
                "key": WidgetKeySerializer(widget_key).data,
            },
            status=status.HTTP_201_CREATED,
        )
