from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from customer.serializers import ContactSerializer, ContactWriteSerializer
from customer.services import ContactService
from customer.views.responses import invalid_data, not_found


class ContactDetailView(APIView):
    """
    GET, PATCH, DELETE /api/v1/guests/<contact_id>/
    Another host's guest is a 404, the same as one that doesn't exist.
    """

    def get(self, request, contact_id):
        contact = ContactService.get_for(request.user, contact_id)
        if contact is None:
            return not_found()
        return Response({"guest": ContactSerializer(contact).data})

    def patch(self, request, contact_id):
        contact = ContactService.get_for(request.user, contact_id)
        if contact is None:
            return not_found()
        serializer = ContactWriteSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return invalid_data(serializer)
        contact = ContactService.update(contact, serializer.validated_data)
        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Guest"),
                "guest": ContactSerializer(contact).data,
            }
        )

    def delete(self, request, contact_id):
        contact = ContactService.get_for(request.user, contact_id)
        if contact is None:
            return not_found()
        ContactService.delete(contact)
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Guest")})
