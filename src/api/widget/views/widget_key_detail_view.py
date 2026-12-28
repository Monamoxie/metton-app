from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from widget.exceptions import InvalidWidgetCalendarError
from widget.serializers import WidgetKeyInputSerializer, WidgetKeySerializer
from widget.services import WidgetKeyService


class WidgetKeyDetailView(APIView):
    """
    GET    /api/v1/widget/keys/<id>/ -> one key.
    PATCH  /api/v1/widget/keys/<id>/ -> change its name, approved websites or options.
    DELETE /api/v1/widget/keys/<id>/ -> turn it off for good; widgets using it stop working.
    """

    permission_classes = [IsAuthenticated]

    def _find(self, request, key_id):
        widget_key = WidgetKeyService.get_owned(request.user, key_id)
        if widget_key is None:
            return None, Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Widget key")},
                status=status.HTTP_404_NOT_FOUND,
            )
        return widget_key, None

    def get(self, request, key_id):
        widget_key, error = self._find(request, key_id)
        if error:
            return error
        return Response({"key": WidgetKeySerializer(widget_key).data})

    def patch(self, request, key_id):
        widget_key, error = self._find(request, key_id)
        if error:
            return error

        serializer = WidgetKeyInputSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        try:
            widget_key = WidgetKeyService.update(widget_key, serializer.validated_data)
        except InvalidWidgetCalendarError:
            return Response(
                {"_message": MessageBag.WIDGET_CALENDAR_NOT_YOURS},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        return Response({"key": WidgetKeySerializer(widget_key).data})

    def delete(self, request, key_id):
        widget_key, error = self._find(request, key_id)
        if error:
            return error
        WidgetKeyService.revoke(widget_key)
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Widget key")})
