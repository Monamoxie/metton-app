from django.http import FileResponse
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from customer.exceptions import AttachmentLimitReachedError, AttachmentNotAllowedError
from customer.models import ContactAttachment
from customer.services import AttachmentService, ContactService
from customer.views.responses import not_found


class ContactAttachmentView(APIView):
    """
    POST /api/v1/guests/<contact_id>/files/  (multipart, field `file`)
    GET, DELETE /api/v1/guests/<contact_id>/files/<file_id>/
    """

    parser_classes = [MultiPartParser]

    def post(self, request, contact_id):
        contact = ContactService.get_for(request.user, contact_id)
        if contact is None:
            return not_found()
        upload = request.FILES.get("file")
        try:
            if upload is None:
                raise AttachmentNotAllowedError()
            attachment = AttachmentService.add(contact, upload)
        except AttachmentNotAllowedError:
            return self._refuse(MessageBag.ATTACHMENT_NOT_ALLOWED)
        except AttachmentLimitReachedError:
            return self._refuse(
                MessageBag.ATTACHMENT_LIMIT_REACHED.format(limit=AttachmentService.MAX_PER_CONTACT)
            )
        return Response(
            {"_message": MessageBag.CREATED_SUCCESSFULLY.format(data="File"), "id": str(attachment.id)},
            status=status.HTTP_201_CREATED,
        )

    def get(self, request, contact_id, file_id):
        attachment = self._find(request, contact_id, file_id)
        if attachment is None or not attachment.file.storage.exists(attachment.file.name):
            return not_found("File")
        # Always a download, never shown in the page, whatever the file claims to be
        response = FileResponse(
            attachment.file.open("rb"),
            as_attachment=True,
            filename=attachment.name,
            content_type="application/octet-stream",
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response

    def delete(self, request, contact_id, file_id):
        attachment = self._find(request, contact_id, file_id)
        if attachment is None:
            return not_found("File")
        attachment.delete()
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="File")})

    @staticmethod
    def _find(request, contact_id, file_id):
        return ContactAttachment.objects.filter(
            pk=file_id, contact_id=contact_id, contact__owner=request.user
        ).first()

    @staticmethod
    def _refuse(message):
        return Response({"_message": message}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
