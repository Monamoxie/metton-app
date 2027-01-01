from django.contrib import admin
from event.models import (
    Event,
    Review,
    Schedule,
    ScheduleBookingRules,
    ScheduleOverride,
    ScheduleWeeklyHours,
)

admin.site.register(Event)
admin.site.register(Schedule)
admin.site.register(ScheduleWeeklyHours)
admin.site.register(ScheduleOverride)
admin.site.register(ScheduleBookingRules)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    """Where Metton staff hide abusive or fake reviews. Nothing a guest wrote can be
    edited, and reviews can't be added here."""

    list_display = ("host", "rating", "author_name", "status", "created_at")
    list_filter = ("status", "rating")
    search_fields = ("host__email", "text", "author_name", "booking__attendees")
    readonly_fields = ("host", "booking", "rating", "text", "author_name", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
