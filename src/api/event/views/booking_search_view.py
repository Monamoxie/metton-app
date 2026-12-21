from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.enums import BookingStatus
from event.serializers.booking_search_result_serializer import BookingSearchResultSerializer
from event.services import BookingSearchService
from event.views.calendar_filter import resolve_calendar_filters


class BookingSearchView(APIView):
    """
    GET /api/v1/event/search/?q=<text>[&calendar=<id>...][&status=<status>][&limit=20][&offset=0]
    -> bookings on every calendar the requester can see whose title, note or guest
    emails contain the text, newest first. Repeat `calendar` to search only some.
    """

    permission_classes = [IsAuthenticated]
    DEFAULT_LIMIT = 20
    MAX_LIMIT = 50

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if not (
            BookingSearchService.MIN_QUERY_LENGTH
            <= len(query)
            <= BookingSearchService.MAX_QUERY_LENGTH
        ):
            return self._invalid("q")

        status_filter = request.query_params.get("status") or None
        if status_filter and status_filter not in {value for value, _ in BookingStatus.options()}:
            return self._invalid("status")

        try:
            limit = int(request.query_params.get("limit", self.DEFAULT_LIMIT))
            offset = int(request.query_params.get("offset", 0))
        except ValueError:
            return self._invalid("limit")
        if not 1 <= limit <= self.MAX_LIMIT:
            return self._invalid("limit")
        if offset < 0:
            return self._invalid("offset")

        calendars, error = resolve_calendar_filters(request)
        if error:
            return error

        bookings, total = BookingSearchService.search(
            request.user,
            query,
            calendars=calendars,
            status=status_filter,
            limit=limit,
            offset=offset,
        )
        return Response(
            {
                "total": total,
                "limit": limit,
                "offset": offset,
                "bookings": BookingSearchResultSerializer(bookings, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    @staticmethod
    def _invalid(field: str):
        return Response(
            {"_message": MessageBag.DATA_IS_INVALID.format(data=field)},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
