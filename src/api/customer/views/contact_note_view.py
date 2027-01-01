from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from customer.models import ContactNote
from customer.serializers import NoteWriteSerializer
from customer.services import ContactService
from customer.views.responses import invalid_data, not_found


class ContactNoteView(APIView):
    """
    POST /api/v1/guests/<contact_id>/notes/
    DELETE /api/v1/guests/<contact_id>/notes/<note_id>/
    """

    def post(self, request, contact_id):
        contact = ContactService.get_for(request.user, contact_id)
        if contact is None:
            return not_found()
        serializer = NoteWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return invalid_data(serializer)
        note = ContactNote.objects.create(contact=contact, **serializer.validated_data)
        return Response(
            {"_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Note"), "id": str(note.id)},
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, contact_id, note_id):
        note = ContactNote.objects.filter(
            pk=note_id, contact_id=contact_id, contact__owner=request.user
        ).first()
        if note is None:
            return not_found("Note")
        note.delete()
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Note")})
