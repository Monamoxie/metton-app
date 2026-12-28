from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from widget.serializers import WidgetKeySerializer
from widget.services import WidgetKeyService


class WidgetKeyRegenerateView(APIView):
    """
    POST /api/v1/widget/keys/<id>/regenerate/ -> a new key text. The old one stops working
    at once, so the host must paste the new snippet wherever the widget is used.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, key_id):
        widget_key = WidgetKeyService.get_owned(request.user, key_id)
        if widget_key is None:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Widget key")},
                status=status.HTTP_404_NOT_FOUND,
            )
        widget_key = WidgetKeyService.regenerate(widget_key)
        return Response({"key": WidgetKeySerializer(widget_key).data})
