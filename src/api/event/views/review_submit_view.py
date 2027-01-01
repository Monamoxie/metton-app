from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import InvalidBookingLinkError, ReviewNotAllowedError
from event.serializers.review_submit_serializer import ReviewSubmitSerializer
from event.services import ReviewService
from event.views.booking_change_errors import booking_change_error_response


class ReviewSubmitView(APIView):
    """
    GET, POST /api/v1/event/review/<token>/
    -> public: the emailed review link. The signed token is the permission.
    """

    permission_classes = [AllowAny]

    def get(self, request, token):
        try:
            booking = ReviewService.booking_for_token(token)
        except InvalidBookingLinkError as error:
            return booking_change_error_response(error)
        return Response(
            {
                "host_name": booking.user.name or booking.user.email,
                "date": booking.start_date,
                "can_review": ReviewService.can_review(booking),
            }
        )

    def post(self, request, token):
        try:
            booking = ReviewService.booking_for_token(token)
        except InvalidBookingLinkError as error:
            return booking_change_error_response(error)

        serializer = ReviewSubmitSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        try:
            ReviewService.submit(booking, **serializer.validated_data)
        except ReviewNotAllowedError:
            return Response(
                {"_message": MessageBag.REVIEW_NOT_ALLOWED}, status=status.HTTP_409_CONFLICT
            )
        return Response({"_message": MessageBag.REVIEW_RECEIVED}, status=status.HTTP_201_CREATED)
