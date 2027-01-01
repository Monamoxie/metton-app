from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from customer.exceptions import DuplicateContactError
from customer.serializers import ContactSerializer, ContactWriteSerializer
from customer.services import ContactService
from customer.views.responses import invalid, invalid_data


class ContactListView(APIView):
    """
    GET /api/v1/guests/?q=&tag=&sort=recent|name|bookings&limit=20&offset=0
    POST /api/v1/guests/  adds a guest by hand
    """

    DEFAULT_LIMIT = 20
    MAX_LIMIT = 100

    def get(self, request):
        sort = request.query_params.get("sort") or "recent"
        if sort not in ContactService.SORTS:
            return invalid("sort")
        try:
            limit = int(request.query_params.get("limit", self.DEFAULT_LIMIT))
            offset = int(request.query_params.get("offset", 0))
        except ValueError:
            return invalid("limit")
        if not 1 <= limit <= self.MAX_LIMIT or offset < 0:
            return invalid("limit")

        contacts, total = ContactService.search(
            request.user,
            query=request.query_params.get("q", "").strip()[:100],
            tag=request.query_params.get("tag", "").strip(),
            sort=sort,
            limit=limit,
            offset=offset,
        )
        return Response(
            {
                "total": total,
                "guests": ContactSerializer(contacts, many=True).data,
                "tags": ContactService.tag_names(request.user),
                "no_show_rate": ContactService.no_show_rate(request.user),
            }
        )

    def post(self, request):
        serializer = ContactWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return invalid_data(serializer)
        try:
            contact = ContactService.create(request.user, serializer.validated_data)
        except DuplicateContactError:
            return Response(
                {"_message": MessageBag.FIELD_IS_DUPLICATE.format(field="guest")},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Guest"),
                "guest": ContactSerializer(contact).data,
            },
            status=status.HTTP_201_CREATED,
        )
