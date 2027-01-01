from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.models import Review
from event.serializers.host_review_serializer import HostReviewSerializer


class ReviewRequestSettingSerializer(serializers.Serializer):
    ask_for_reviews = serializers.BooleanField()


class ReviewListView(APIView):
    """
    GET /api/v1/event/reviews/  the signed-in host's reviews, to read only: a host has no
    say in which of them are shown
    PATCH /api/v1/event/reviews/ {"ask_for_reviews": true|false}
    """

    MAX_LISTED = 200

    def get(self, request):
        reviews = Review.objects.filter(host=request.user).select_related("booking")
        return Response(
            {
                "reviews": HostReviewSerializer(reviews[: self.MAX_LISTED], many=True).data,
                "ask_for_reviews": request.user.review_requests_enabled,
            }
        )

    def patch(self, request):
        serializer = ReviewRequestSettingSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        request.user.review_requests_enabled = serializer.validated_data["ask_for_reviews"]
        request.user.save(update_fields=["review_requests_enabled"])
        return Response(
            {"_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Setting")}
        )
