from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.serializers.public_review_serializer import PublicReviewSerializer
from event.services import ReviewService
from identity.models.user import User


class PublicReviewView(APIView):
    """
    GET /api/v1/event/<public_id>/reviews/
    -> public: the host's approved reviews with their number and average.
    """

    permission_classes = [AllowAny]

    def get(self, request, public_id):
        host = User.objects.filter(public_id=public_id).first()
        if not host:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="User")},
                status=status.HTTP_404_NOT_FOUND,
            )
        summary = ReviewService.public_summary(host)
        summary["reviews"] = PublicReviewSerializer(summary["reviews"], many=True).data
        return Response(summary)
