from rest_framework import serializers

from event.serializers.public_review_serializer import PublicReviewSerializer
from event.services.booking_invite_service import BookingInviteService


class HostReviewSerializer(PublicReviewSerializer):
    id = serializers.UUIDField()
    status = serializers.CharField()
    guest_emails = serializers.SerializerMethodField()

    def get_guest_emails(self, review) -> list[str]:
        return BookingInviteService.guest_emails(review.booking)
