from rest_framework.response import Response
from rest_framework.views import APIView

from customer.serializers import TimelineItemSerializer
from customer.services import ContactService, TimelineService
from customer.views.responses import not_found


class ContactTimelineView(APIView):
    """GET /api/v1/guests/<contact_id>/timeline/"""

    def get(self, request, contact_id):
        contact = ContactService.get_for(request.user, contact_id)
        if contact is None:
            return not_found()
        items = TimelineService.for_contact(contact)
        return Response({"items": TimelineItemSerializer(items, many=True).data})
