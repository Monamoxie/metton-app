from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.models import Review
from event.serializers.host_review_serializer import HostReviewSerializer


class ReviewModerationSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[Review.Status.APPROVED, Review.Status.HIDDEN])


class ReviewDetailView(APIView):
    """
    PATCH /api/v1/event/reviews/<review_id>/ {"status": "approved"|"hidden"}
    -> the host shows or hides a review. Its words and rating can't be changed.
    """

    def patch(self, request, review_id):
        review = (
            Review.objects.filter(pk=review_id, host=request.user).select_related("booking").first()
        )
        if review is None:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Review")},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ReviewModerationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        review.status = serializer.validated_data["status"]
        review.save(update_fields=["status"])
        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Review"),
                "review": HostReviewSerializer(review).data,
            }
        )
