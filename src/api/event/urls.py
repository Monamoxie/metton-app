from django.urls import path

from event.views import (
    BookingCancelView,
    BookingDecisionView,
    BookingNoShowView,
    BookingSearchView,
    BookingThankYouView,
    BookingView,
    CalendarBlockDetailView,
    CalendarBlockView,
    CalendarDetailView,
    CalendarListView,
    CalendarMemberView,
    CalendarView,
    CreateBookingView,
    ManagedBookingCancelView,
    ManagedBookingRescheduleView,
    ManagedBookingView,
    PublicProfileView,
    ScheduleDetailView,
    ScheduleOverrideView,
    TeamAvailabilityView,
    UpcomingBookingsView,
    UserAvailableSlotsView,
)

urlpatterns = [
    path("<str:public_id>/book", BookingView.as_view(), name="book"),
    path("schedule/", ScheduleDetailView.as_view(), name="schedule-detail"),
    path("calendars/", CalendarListView.as_view(), name="calendar-list"),
    path("calendars/<uuid:calendar_id>/", CalendarDetailView.as_view(), name="calendar-detail"),
    path("calendars/<uuid:calendar_id>/members/", CalendarMemberView.as_view(), name="calendar-members"),
    path(
        "calendars/<uuid:calendar_id>/members/<str:user_id>/",
        CalendarMemberView.as_view(),
        name="calendar-member",
    ),
    path(
        "calendars/<uuid:calendar_id>/team-availability/",
        TeamAvailabilityView.as_view(),
        name="calendar-team-availability",
    ),
    path("calendars/<uuid:calendar_id>/blocks/", CalendarBlockView.as_view(), name="calendar-blocks"),
    path(
        "calendars/<uuid:calendar_id>/blocks/<uuid:block_id>/",
        CalendarBlockDetailView.as_view(),
        name="calendar-block",
    ),
    path("search/", BookingSearchView.as_view(), name="booking-search"),
    path("calendar/", CalendarView.as_view(), name="calendar"),
    path("calendar/upcoming/", UpcomingBookingsView.as_view(), name="calendar-upcoming"),
    path(
        "bookings/<uuid:booking_id>/accept/",
        BookingDecisionView.as_view(action="accept"),
        name="booking-accept",
    ),
    path(
        "bookings/<uuid:booking_id>/decline/",
        BookingDecisionView.as_view(action="decline"),
        name="booking-decline",
    ),
    path(
        "bookings/<uuid:booking_id>/cancel/",
        BookingCancelView.as_view(),
        name="booking-cancel",
    ),
    path(
        "bookings/<uuid:booking_id>/thank-you/",
        BookingThankYouView.as_view(),
        name="booking-thank-you",
    ),
    path(
        "bookings/<uuid:booking_id>/no-show/",
        BookingNoShowView.as_view(),
        name="booking-no-show",
    ),
    path("manage/<str:token>/", ManagedBookingView.as_view(), name="managed-booking"),
    path(
        "manage/<str:token>/cancel/",
        ManagedBookingCancelView.as_view(),
        name="managed-booking-cancel",
    ),
    path(
        "manage/<str:token>/reschedule/",
        ManagedBookingRescheduleView.as_view(),
        name="managed-booking-reschedule",
    ),
    path(
        "schedule/overrides/",
        ScheduleOverrideView.as_view(),
        name="schedule-override-create",
    ),
    path(
        "schedule/overrides/<str:date>/",
        ScheduleOverrideView.as_view(),
        name="schedule-override-delete",
    ),
    path(
        "<str:public_id>/slots/",
        UserAvailableSlotsView.as_view(),
        name="user-available-slots",
    ),
    path(
        "<str:public_id>/public-profile/",
        PublicProfileView.as_view(),
        name="public-profile",
    ),
    path(
        "<str:public_id>/book/",
        CreateBookingView.as_view(),
        name="create-booking",
    ),
]
