import smtplib
import uuid
import importlib
import json
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from unittest.mock import patch

from django.core import mail
from django.core.cache import caches
from django.utils import timezone
from icalendar import Calendar

from django.apps import apps as real_apps
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from event.enums import BookingStatus, CalendarKind, EventTypes
from event.models import EventType, BookingReminder, Review, WaitlistEntry, ScheduleBookingRules, Calendar as CalendarModel, Event, Schedule, ScheduleOverride, ScheduleWeeklyHours
from core.services import EmailService, EventService
from event.exceptions import BookingConflictError, BookingOutsideHoursError, InvalidBookingLinkError
from event.services.dashboard_service import DashboardService
from event.signals import (
    booking_accepted,
    booking_cancelled,
    booking_created,
    booking_declined,
    booking_rescheduled,
)
from event.services import (
    AvailabilityService,
    BookingInviteService,
    BookingManageService,
    BookingReminderService,
    BookingThankYouService,
    BookingService,
    CalendarAccessService,
    CalendarManagementService,
    ReviewService,
    ScheduleService,
    TeamAvailabilityService,
)
from django.db import IntegrityError, transaction
from django.db.models import F
from identity.models.user import User
from workspace.enums import WorkspaceRoleName
from workspace.models import Workspace, WorkspaceMembership, WorkspaceRole


def open_all_hours(schedule):
    """Make every moment of every day bookable, for tests about something other than hours."""
    for day in range(7):
        ScheduleWeeklyHours.objects.create(
            schedule=schedule, day_of_week=day, start_time=time(0, 0), end_time=time(23, 59, 59)
        )
    return schedule


class BookingViewTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def test_valid_booking_creates_a_public_event(self):
        tomorrow = date.today() + timedelta(days=1)
        response = self.client.post(
            f"/meet/{self.host.public_id}/book",
            data=json.dumps(
                {
                    "start_date": str(tomorrow),
                    "start_time": "10:00",
                    "end_date": str(tomorrow),
                    "end_time": "10:30",
                    "frequencies": "['no']",
                    "title": "Intro call",
                    "email": "guest@example.com",
                    "note": "Looking forward to it",
                    "user_timezone": "UTC",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        event = Event.objects.get(user=self.host)
        self.assertEqual(event.type, EventTypes.PUBLIC.value)
        self.assertEqual(event.title, "Intro call")

    def test_saved_event_uses_the_submitted_timezone_not_a_hardcoded_utc(self):
        tomorrow = date.today() + timedelta(days=1)
        self.client.post(
            f"/meet/{self.host.public_id}/book",
            data=json.dumps(
                {
                    "start_date": str(tomorrow),
                    "start_time": "10:00",
                    "end_date": str(tomorrow),
                    "end_time": "10:30",
                    "frequencies": "['no']",
                    "title": "Intro call",
                    "email": "guest@example.com",
                    "note": "Looking forward to it",
                    "user_timezone": "America/New_York",
                }
            ),
            content_type="application/json",
        )

        event = Event.objects.get(user=self.host)
        self.assertEqual(event.timezone, "America/New_York")

    def test_booking_for_unknown_user_returns_400(self):
        tomorrow = date.today() + timedelta(days=1)
        response = self.client.post(
            "/meet/no-such-user/book",
            data=json.dumps(
                {
                    "start_date": str(tomorrow),
                    "start_time": "10:00",
                    "end_date": str(tomorrow),
                    "end_time": "10:30",
                    "frequencies": "['no']",
                    "title": "Intro call",
                    "email": "guest@example.com",
                    "note": "Looking forward to it",
                    "user_timezone": "UTC",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Event.objects.exists())


class BookingWorkingHoursTests(APITestCase):
    """The public API refuses a booking outside the host's working hours, whatever the
    booking page offered. 2030-01-08 is a Tuesday (day 2, Sun=0)."""

    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        self.schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="Europe/London", is_default=True
        )
        # Mon-Fri 09:00-17:00 London time
        for day in range(1, 6):
            ScheduleWeeklyHours.objects.create(
                schedule=self.schedule, day_of_week=day, start_time=time(9), end_time=time(17)
            )

    def _book(self, **overrides):
        payload = {
            "start_date": "2030-01-08",
            "start_time": "10:00:00",
            "end_date": "2030-01-08",
            "end_time": "10:30:00",
            "title": "Intro call",
            "email": "guest@example.com",
            "user_timezone": "Europe/London",
            "repeat_type": "no",
        }
        payload.update(overrides)
        return self.client.post(
            f"/api/v1/event/{self.host.public_id}/book/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_a_booking_inside_the_hours_is_accepted(self):
        self.assertEqual(self._book().status_code, 201)

    def test_a_booking_that_ends_exactly_at_closing_is_accepted(self):
        self.assertEqual(self._book(start_time="16:30:00", end_time="17:00:00").status_code, 201)

    def test_a_booking_before_opening_is_refused(self):
        response = self._book(start_time="08:00:00", end_time="08:30:00")

        self.assertEqual(response.status_code, 422)
        self.assertIn("working hours", response.json()["message"])
        self.assertEqual(Event.objects.count(), 0)

    def test_a_booking_running_past_closing_is_refused(self):
        self.assertEqual(self._book(start_time="16:45:00", end_time="17:15:00").status_code, 422)

    def test_a_booking_on_a_day_with_no_hours_is_refused(self):
        # Saturday 12 Jan 2030
        response = self._book(start_date="2030-01-12", end_date="2030-01-12")

        self.assertEqual(response.status_code, 422)

    def test_a_day_blocked_by_an_override_is_refused(self):
        ScheduleOverride.objects.create(
            schedule=self.schedule, date=date(2030, 1, 8), is_unavailable=True
        )

        self.assertEqual(self._book().status_code, 422)

    def test_an_override_with_its_own_hours_replaces_the_weekly_ones(self):
        ScheduleOverride.objects.create(
            schedule=self.schedule,
            date=date(2030, 1, 12),
            is_unavailable=False,
            start_time=time(10),
            end_time=time(12),
        )

        response = self._book(start_date="2030-01-12", end_date="2030-01-12")

        self.assertEqual(response.status_code, 201)

    def test_the_guests_timezone_is_converted_before_checking(self):
        # 10:00 in New York is 15:00 in London: inside the hours. 05:00 there is 10:00 London.
        ok = self._book(user_timezone="America/New_York", start_time="10:00:00", end_time="10:30:00")
        # 14:00 in New York is 19:00 in London: after closing.
        late = self._book(user_timezone="America/New_York", start_time="14:00:00", end_time="14:30:00")

        self.assertEqual(ok.status_code, 201)
        self.assertEqual(late.status_code, 422)

    def test_a_repeating_booking_is_refused_if_any_date_is_outside(self):
        # Every Tue and Sat for a few weeks: the Saturdays have no hours
        response = self._book(
            repeat_type="weekly", days=["2", "6"], end_recur="2030-01-31"
        )

        self.assertEqual(response.status_code, 422)

    def test_a_repeating_booking_on_open_days_is_accepted(self):
        response = self._book(repeat_type="weekly", days=["2", "4"], end_recur="2030-01-31")

        self.assertEqual(response.status_code, 201)

    def test_a_host_with_no_schedule_has_set_no_hours_so_nothing_is_checked(self):
        self.schedule.delete()

        self.assertEqual(self._book(start_time="03:00:00", end_time="03:30:00").status_code, 201)

    def test_rescheduling_into_closed_hours_is_refused_and_leaves_the_booking_alone(self):
        booking = Event.objects.get(pk=self._book().json()["data"]["booking"]["id"])
        token = BookingManageService.make_token(booking)

        response = self.client.post(
            f"/api/v1/event/manage/{token}/reschedule/",
            {
                "start_date": "2030-01-09",
                "start_time": "20:00:00",
                "end_date": "2030-01-09",
                "end_time": "20:30:00",
                "user_timezone": "Europe/London",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 422)
        booking.refresh_from_db()
        self.assertEqual(booking.start_date, date(2030, 1, 8))


class BookingDuplicatePreventionTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.tomorrow = date.today() + timedelta(days=1)

    def _book(self, start_time="10:00", end_time="10:30"):
        return self.client.post(
            f"/meet/{self.host.public_id}/book",
            data=json.dumps(
                {
                    "start_date": str(self.tomorrow),
                    "start_time": start_time,
                    "end_date": str(self.tomorrow),
                    "end_time": end_time,
                    "frequencies": "['no']",
                    "title": "Intro call",
                    "email": "guest@example.com",
                    "note": "Looking forward to it",
                    "user_timezone": "UTC",
                }
            ),
            content_type="application/json",
        )

    def test_overlapping_booking_is_rejected_by_default(self):
        first = self._book()
        self.assertEqual(first.status_code, 200)

        second = self._book(start_time="10:15", end_time="10:45")

        self.assertEqual(second.status_code, 400)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 1)

    def test_overlapping_booking_allowed_when_host_opts_in(self):
        schedule = open_all_hours(Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="UTC", is_default=True
        ))
        ScheduleService.update_booking_rules(schedule, allow_multiple_per_slot=True)

        self._book()
        second = self._book(start_time="10:15", end_time="10:45")

        self.assertEqual(second.status_code, 200)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 2)

    def test_overlapping_booking_rejected_even_with_no_schedule_at_all(self):
        # Default-false path: no Schedule/ScheduleBookingRules exists for this host yet.
        self._book()
        second = self._book(start_time="10:00", end_time="10:30")

        self.assertEqual(second.status_code, 400)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 1)

    def test_non_overlapping_bookings_both_succeed(self):
        first = self._book(start_time="09:00", end_time="09:30")
        second = self._book(start_time="10:00", end_time="10:30")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 2)


class BookingCalendarViewTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def test_repeat_choices_are_the_three_ui_options(self):
        response = self.client.get(f"/meet/{self.host.public_id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["repeat_choices"],
            {"no": "Does not repeat", "daily": "Daily", "weekly": "Weekly"},
        )

    def test_day_choices_are_the_seven_days_with_no_no_repeat_entry(self):
        response = self.client.get(f"/meet/{self.host.public_id}")

        day_choices = response.context["day_choices"]
        self.assertNotIn("no", day_choices)
        self.assertEqual(len(day_choices), 7)
        self.assertEqual(day_choices["0"], "Every Sunday")
        self.assertEqual(day_choices["6"], "Every Saturday")


class UserBusinessHoursViewTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def test_returns_business_hours_from_the_schedule_weekly_hours(self):
        schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="UTC", is_default=True
        )
        ScheduleWeeklyHours.objects.create(
            schedule=schedule,
            day_of_week=1,
            start_time=time(9, 0),
            end_time=time(17, 0),
        )

        response = self.client.get(f"/business-hours/{self.host.public_id}")
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["startTime"], "09:00")
        self.assertEqual(data[0]["endTime"], "17:00")
        self.assertEqual(data[0]["daysOfWeek"], [1])

    def test_ignores_stale_legacy_business_hours_events_with_no_schedule(self):
        # Simulates pre-migration data with no corresponding Schedule — the bug being fixed:
        # this endpoint used to read straight from these Event rows regardless of whether the
        # host's Schedule had since moved on.
        Event.objects.create(
            user=self.host,
            title="Business Hours",
            type=EventTypes.BUSINESS_HOURS.value,
            start_date=date.today(),
            start_time=time(9, 0),
            end_date=date.today(),
            end_time=time(17, 0),
            timezone="UTC",
        )

        response = self.client.get(f"/business-hours/{self.host.public_id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_no_schedule_returns_empty_list(self):
        response = self.client.get(f"/business-hours/{self.host.public_id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_reflects_hours_changed_via_the_schedule_service_immediately(self):
        schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="UTC", is_default=True
        )
        ScheduleWeeklyHours.objects.create(
            schedule=schedule, day_of_week=1, start_time=time(9, 0), end_time=time(17, 0)
        )

        ScheduleService.replace_weekly_hours(
            schedule,
            [{"day_of_week": 2, "start_time": time(10, 0), "end_time": time(14, 0)}],
        )

        response = self.client.get(f"/business-hours/{self.host.public_id}")
        data = response.json()

        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["daysOfWeek"], [2])
        self.assertEqual(data[0]["startTime"], "10:00")


def _next_occurrence(day_of_week_ours: int) -> date:
    """The next date matching our day-of-week convention (Sunday=0..Saturday=6), always
    strictly in the future so tests never land on "today" and collide with min-notice logic."""
    today = date.today()
    target_python_weekday = (day_of_week_ours - 1) % 7
    days_ahead = (target_python_weekday - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return today + timedelta(days=days_ahead)


MONDAY = 1  # our day_of_week convention


class ScheduleDetailViewTests(APITestCase):
    url = "/api/v1/event/schedule/"

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.host)

    def test_get_returns_404_when_no_schedule_exists(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_patch_creates_default_schedule_and_sets_weekly_hours(self):
        response = self.client.patch(
            self.url,
            {
                "timezone": "UTC",
                "weekly_hours": [
                    {"day_of_week": MONDAY, "start_time": "09:00", "end_time": "17:00"}
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        schedule = Schedule.objects.get(user=self.host, is_default=True)
        self.assertEqual(schedule.timezone, "UTC")
        self.assertEqual(ScheduleWeeklyHours.objects.filter(schedule=schedule).count(), 1)

    def test_patch_replaces_weekly_hours_rather_than_appending(self):
        self.client.patch(
            self.url,
            {"weekly_hours": [{"day_of_week": MONDAY, "start_time": "09:00", "end_time": "12:00"}]},
            format="json",
        )

        response = self.client.patch(
            self.url,
            {"weekly_hours": [{"day_of_week": MONDAY, "start_time": "13:00", "end_time": "17:00"}]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        schedule = Schedule.objects.get(user=self.host, is_default=True)
        hours = ScheduleWeeklyHours.objects.filter(schedule=schedule)
        self.assertEqual(hours.count(), 1)
        self.assertEqual(str(hours.first().start_time), "13:00:00")

    def test_patch_updates_booking_rules(self):
        response = self.client.patch(
            self.url,
            {"booking_rules": {"min_notice_minutes": 60, "daily_booking_limit": 3}},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        schedule = Schedule.objects.get(user=self.host, is_default=True)
        self.assertEqual(schedule.booking_rules.min_notice_minutes, 60)
        self.assertEqual(schedule.booking_rules.daily_booking_limit, 3)

    def test_patch_rejects_end_time_before_start_time(self):
        response = self.client.patch(
            self.url,
            {"weekly_hours": [{"day_of_week": MONDAY, "start_time": "17:00", "end_time": "09:00"}]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)

    def test_get_returns_schedule_after_patch(self):
        self.client.patch(
            self.url,
            {"weekly_hours": [{"day_of_week": MONDAY, "start_time": "09:00", "end_time": "17:00"}]},
            format="json",
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()["data"]["schedule"]["weekly_hours"]), 1)


class ScheduleOverrideViewTests(APITestCase):
    create_url = "/api/v1/event/schedule/overrides/"

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.host)
        self.override_date = _next_occurrence(MONDAY)

    def test_post_creates_an_override(self):
        response = self.client.post(
            self.create_url, {"date": str(self.override_date)}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(ScheduleOverride.objects.filter(date=self.override_date).exists())

    def test_post_duplicate_date_returns_400(self):
        self.client.post(self.create_url, {"date": str(self.override_date)}, format="json")

        response = self.client.post(
            self.create_url, {"date": str(self.override_date)}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_custom_hours_without_times_returns_422(self):
        response = self.client.post(
            self.create_url,
            {"date": str(self.override_date), "is_unavailable": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)

    def test_delete_removes_override(self):
        self.client.post(self.create_url, {"date": str(self.override_date)}, format="json")

        response = self.client.delete(f"{self.create_url}{self.override_date}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(ScheduleOverride.objects.filter(date=self.override_date).exists())

    def test_delete_unknown_date_returns_404(self):
        response = self.client.delete(f"{self.create_url}{self.override_date}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_invalid_date_format_returns_422(self):
        response = self.client.delete(f"{self.create_url}not-a-date/")

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)


class AvailabilityServiceTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="UTC", is_default=True
        )
        self.monday = _next_occurrence(MONDAY)

    def _set_weekly_hours(self, day_of_week, start, end):
        return ScheduleWeeklyHours.objects.create(
            schedule=self.schedule,
            day_of_week=day_of_week,
            start_time=time.fromisoformat(start),
            end_time=time.fromisoformat(end),
        )

    def test_generates_slots_within_weekly_hours(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(len(slots), 2)

    def test_no_weekly_hours_means_no_slots(self):
        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(slots, [])

    def test_split_hours_same_day(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")
        self._set_weekly_hours(MONDAY, "13:00", "14:00")

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(len(slots), 4)

    def test_override_blocks_a_normally_available_day(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")
        ScheduleOverride.objects.create(
            schedule=self.schedule, date=self.monday, is_unavailable=True
        )

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(slots, [])

    def test_override_with_custom_hours_replaces_weekly_hours(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")
        ScheduleOverride.objects.create(
            schedule=self.schedule,
            date=self.monday,
            is_unavailable=False,
            start_time=time(14, 0),
            end_time=time(15, 0),
        )

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(len(slots), 2)
        self.assertEqual(slots[0]["start"].hour, 14)

    def test_excludes_slots_overlapping_existing_booking(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")
        Event.objects.create(
            user=self.host,
            title="Existing booking",
            type=EventTypes.PUBLIC.value,
            start_date=self.monday,
            start_time=time(9, 0),
            end_date=self.monday,
            end_time=time(9, 30),
            timezone="UTC",
        )

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0]["start"].hour, 9)
        self.assertEqual(slots[0]["start"].minute, 30)

    def test_buffer_prevents_back_to_back_booking(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")
        ScheduleService.update_booking_rules(
            self.schedule, buffer_before_minutes=15, buffer_after_minutes=15
        )
        Event.objects.create(
            user=self.host,
            title="Existing booking",
            type=EventTypes.PUBLIC.value,
            start_date=self.monday,
            start_time=time(9, 0),
            end_date=self.monday,
            end_time=time(9, 30),
            timezone="UTC",
        )

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        # 09:30 slot would start right when the buffer-padded booking ends at 09:45 —
        # still blocked, so only nothing fits before 10:00 closes the window.
        self.assertEqual(slots, [])

    def test_daily_booking_limit_blocks_further_slots(self):
        self._set_weekly_hours(MONDAY, "09:00", "12:00")
        ScheduleService.update_booking_rules(self.schedule, daily_booking_limit=1)
        Event.objects.create(
            user=self.host,
            title="Existing booking",
            type=EventTypes.PUBLIC.value,
            start_date=self.monday,
            start_time=time(9, 0),
            end_date=self.monday,
            end_time=time(9, 30),
            timezone="UTC",
        )

        slots = AvailabilityService.get_available_slots(
            self.schedule, self.monday, self.monday, duration_minutes=30
        )

        self.assertEqual(slots, [])

    def test_min_notice_excludes_todays_slots(self):
        self._set_weekly_hours(MONDAY, "09:00", "10:00")
        ScheduleService.update_booking_rules(self.schedule, min_notice_minutes=24 * 60)
        today = date.today()
        self._set_weekly_hours((today.weekday() + 1) % 7, "00:00", "23:59")

        slots = AvailabilityService.get_available_slots(
            self.schedule, today, today, duration_minutes=30
        )

        self.assertEqual(slots, [])

    def test_has_conflicting_booking_true_for_overlap(self):
        Event.objects.create(
            user=self.host,
            title="Existing booking",
            type=EventTypes.PUBLIC.value,
            start_date=self.monday,
            start_time=time(9, 0),
            end_date=self.monday,
            end_time=time(9, 30),
            timezone="UTC",
        )

        self.assertTrue(
            AvailabilityService.has_conflicting_booking(
                self.host, self.monday, time(9, 15), self.monday, time(9, 45), "UTC"
            )
        )

    def test_has_conflicting_booking_false_when_no_overlap(self):
        Event.objects.create(
            user=self.host,
            title="Existing booking",
            type=EventTypes.PUBLIC.value,
            start_date=self.monday,
            start_time=time(9, 0),
            end_date=self.monday,
            end_time=time(9, 30),
            timezone="UTC",
        )

        self.assertFalse(
            AvailabilityService.has_conflicting_booking(
                self.host, self.monday, time(9, 30), self.monday, time(10, 0), "UTC"
            )
        )

    def test_has_conflicting_booking_respects_buffers(self):
        Event.objects.create(
            user=self.host,
            title="Existing booking",
            type=EventTypes.PUBLIC.value,
            start_date=self.monday,
            start_time=time(9, 0),
            end_date=self.monday,
            end_time=time(9, 30),
            timezone="UTC",
        )

        self.assertTrue(
            AvailabilityService.has_conflicting_booking(
                self.host,
                self.monday,
                time(9, 30),
                self.monday,
                time(10, 0),
                "UTC",
                buffer_before_minutes=15,
            )
        )


class UserAvailableSlotsViewTests(APITestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="UTC", is_default=True
        )
        self.monday = _next_occurrence(MONDAY)
        ScheduleWeeklyHours.objects.create(
            schedule=self.schedule,
            day_of_week=MONDAY,
            start_time=time(9, 0),
            end_time=time(10, 0),
        )

    def test_returns_slots_for_public_id(self):
        response = self.client.get(
            f"/api/v1/event/{self.host.public_id}/slots/",
            {"start": str(self.monday), "end": str(self.monday), "duration": 30},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()["data"]["slots"]), 2)

    def test_unknown_public_id_returns_404(self):
        response = self.client.get(
            "/api/v1/event/no-such-user/slots/",
            {"start": str(self.monday), "end": str(self.monday)},
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_missing_schedule_returns_empty_list(self):
        other_host = User.objects.create_user(
            email="other@example.com", password="password123"
        )

        response = self.client.get(
            f"/api/v1/event/{other_host.public_id}/slots/",
            {"start": str(self.monday), "end": str(self.monday)},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["data"]["slots"], [])

    def test_invalid_date_format_returns_422(self):
        response = self.client.get(
            f"/api/v1/event/{self.host.public_id}/slots/",
            {"start": "not-a-date", "end": str(self.monday)},
        )

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)


class LegacyScheduleMigrationTests(TestCase):
    """Exercises the METTON-530 data migration's transform function directly against the
    real (current) model classes — same field shapes the migration's historical `apps.get_model`
    would see, since nothing about these fields has changed since. No migration-replay tooling
    is installed in this project, so this is the practical equivalent."""

    def setUp(self):
        self.migration = importlib.import_module(
            "event.migrations."
            "0002_schedule_schedulebookingrules_scheduleweeklyhours_and_more"
        )
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def test_business_hours_events_become_weekly_hours(self):
        Event.objects.create(
            user=self.host,
            title="Business Hours",
            type=EventTypes.BUSINESS_HOURS.value,
            start_date=date(2026, 1, 5),  # a Monday
            start_time=time(9, 0),
            end_date=date(2026, 1, 5),
            end_time=time(17, 0),
            frequency="1,2,3,4,5",
            timezone="Europe/London",
        )

        self.migration.migrate_legacy_business_hours_and_unavailable(real_apps, None)

        schedule = Schedule.objects.get(user=self.host, is_default=True)
        self.assertEqual(schedule.timezone, "Europe/London")
        days = set(
            ScheduleWeeklyHours.objects.filter(schedule=schedule).values_list(
                "day_of_week", flat=True
            )
        )
        self.assertEqual(days, {1, 2, 3, 4, 5})

    def test_unavailable_events_become_overrides(self):
        Event.objects.create(
            user=self.host,
            title="Unavailable",
            type=EventTypes.UNAVAILABLE.value,
            start_date=date(2026, 12, 25),
            start_time=time(0, 0),
            end_date=date(2026, 12, 25),
            end_time=time(23, 59),
            timezone="UTC",
        )

        self.migration.migrate_legacy_business_hours_and_unavailable(real_apps, None)

        schedule = Schedule.objects.get(user=self.host, is_default=True)
        self.assertTrue(
            ScheduleOverride.objects.filter(
                schedule=schedule, date=date(2026, 12, 25), is_unavailable=True
            ).exists()
        )


class PublicProfileViewTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com",
            password="password123",
            name="Alex Morgan",
            company="Acme Co",
            position="Consultant",
            profile_summary="Helping founders scope their MVP.",
        )

    def test_returns_the_hosts_public_profile(self):
        response = self.client.get(f"/api/v1/event/{self.host.public_id}/public-profile/")

        self.assertEqual(response.status_code, 200)
        profile = response.json()["data"]["profile"]
        self.assertEqual(profile["name"], "Alex Morgan")
        self.assertEqual(profile["company"], "Acme Co")
        self.assertEqual(profile["position"], "Consultant")
        self.assertEqual(profile["profile_summary"], "Helping founders scope their MVP.")

    def test_unknown_public_id_returns_404(self):
        response = self.client.get("/api/v1/event/no-such-user/public-profile/")

        self.assertEqual(response.status_code, 404)


class CreateBookingViewTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.tomorrow = date.today() + timedelta(days=1)

    def _book(self, **overrides):
        payload = {
            "start_date": str(self.tomorrow),
            "start_time": "10:00:00",
            "end_date": str(self.tomorrow),
            "end_time": "10:30:00",
            "title": "Intro call",
            "email": "guest@example.com",
            "note": "Looking forward to it",
            "user_timezone": "UTC",
            "repeat_type": "no",
        }
        payload.update(overrides)
        return self.client.post(
            f"/api/v1/event/{self.host.public_id}/book/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_valid_single_booking_creates_a_public_event(self):
        response = self._book()

        self.assertEqual(response.status_code, 201)
        event = Event.objects.get(user=self.host)
        self.assertEqual(event.type, EventTypes.PUBLIC.value)
        self.assertEqual(event.title, "Intro call")
        self.assertEqual(event.attendees, "guest@example.com")
        self.assertEqual(event.frequency, "")

    def test_weekly_recurring_booking_persists_the_correct_frequency(self):
        response = self._book(
            repeat_type="weekly",
            days=["1", "3"],
            end_recur=str(self.tomorrow + timedelta(days=30)),
        )

        self.assertEqual(response.status_code, 201)
        event = Event.objects.get(user=self.host)
        self.assertEqual(set(event.frequency.split(",")), {"1", "3"})
        self.assertEqual(event.end_recur, self.tomorrow + timedelta(days=30))

    def test_daily_recurring_booking_persists_all_seven_days(self):
        response = self._book(
            repeat_type="daily",
            end_recur=str(self.tomorrow + timedelta(days=30)),
        )

        self.assertEqual(response.status_code, 201)
        event = Event.objects.get(user=self.host)
        self.assertEqual(set(event.frequency.split(",")), {"0", "1", "2", "3", "4", "5", "6"})

    def test_overlapping_booking_rejected_by_default(self):
        first = self._book()
        self.assertEqual(first.status_code, 201)

        second = self._book(start_time="10:15:00", end_time="10:45:00")

        self.assertEqual(second.status_code, 422)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 1)

    def test_overlapping_booking_allowed_when_host_opts_in(self):
        schedule = open_all_hours(
            Schedule.objects.create(
                user=self.host, name="Working Hours", timezone="UTC", is_default=True
            )
        )
        ScheduleService.update_booking_rules(schedule, allow_multiple_per_slot=True)

        self._book()
        second = self._book(start_time="10:15:00", end_time="10:45:00")

        self.assertEqual(second.status_code, 201)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 2)

    def test_weekly_repeat_without_days_is_rejected_with_a_real_error_message(self):
        response = self._book(
            repeat_type="weekly",
            end_recur=str(self.tomorrow + timedelta(days=30)),
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("days", response.json()["errors"])
        self.assertFalse(Event.objects.exists())

    def test_repeating_booking_without_end_recur_is_rejected(self):
        response = self._book(repeat_type="weekly", days=["1"])

        self.assertEqual(response.status_code, 422)
        self.assertIn("end_recur", response.json()["errors"])

    def test_unknown_public_id_returns_404(self):
        response = self.client.post(
            "/api/v1/event/no-such-user/book/",
            data=json.dumps(
                {
                    "start_date": str(self.tomorrow),
                    "start_time": "10:00:00",
                    "end_date": str(self.tomorrow),
                    "end_time": "10:30:00",
                    "email": "guest@example.com",
                    "user_timezone": "UTC",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)


class BookingInviteServiceTests(TestCase):
    # 2030-01-08 is a Tuesday
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person"
        )

    def _event(self, **overrides):
        fields = {
            "user": self.host,
            "title": "Intro call",
            "start_date": date(2030, 1, 8),
            "start_time": time(10, 0),
            "end_date": date(2030, 1, 8),
            "end_time": time(10, 30),
            "type": EventTypes.PUBLIC.value,
            "note": "Looking forward to it",
            "timezone": "America/New_York",
            "attendees": "guest@example.com",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def _vevent(self, event):
        ics = BookingInviteService.build_ics(event, "Host Person", "host@example.com")
        calendar = Calendar.from_ical(ics)
        return calendar, calendar.walk("VEVENT")[0]

    def test_one_off_booking_is_an_invite_in_the_booking_timezone(self):
        calendar, vevent = self._vevent(self._event())

        self.assertEqual(calendar["METHOD"], "REQUEST")
        self.assertEqual(vevent["UID"], f"{Event.objects.get().id}@metton")
        self.assertEqual(str(vevent["SUMMARY"]), "Intro call")
        self.assertEqual(str(vevent["DESCRIPTION"]), "Looking forward to it")
        self.assertEqual(vevent.decoded("DTSTART").tzinfo.key, "America/New_York")
        self.assertEqual(vevent.decoded("DTSTART").replace(tzinfo=None), datetime(2030, 1, 8, 10, 0))
        self.assertEqual(vevent.decoded("DTEND").replace(tzinfo=None), datetime(2030, 1, 8, 10, 30))
        self.assertNotIn("RRULE", vevent)
        self.assertEqual(
            [str(tz["TZID"]) for tz in calendar.walk("VTIMEZONE")], ["America/New_York"]
        )

    def test_invite_names_the_host_as_organizer_and_the_guest_as_attendee(self):
        _, vevent = self._vevent(self._event())

        self.assertEqual(str(vevent["ORGANIZER"]), "mailto:host@example.com")
        self.assertEqual(vevent["ORGANIZER"].params["CN"], "Host Person")
        self.assertEqual(str(vevent["ATTENDEE"]), "mailto:guest@example.com")
        self.assertEqual(vevent["ATTENDEE"].params["PARTSTAT"], "ACCEPTED")

    def test_untitled_booking_falls_back_to_meeting_with_host(self):
        _, vevent = self._vevent(self._event(title=""))

        self.assertEqual(str(vevent["SUMMARY"]), "Meeting with Host Person")

    def test_weekly_booking_repeats_on_its_days_until_end_recur(self):
        _, vevent = self._vevent(
            self._event(frequency="1,3", end_recur=date(2030, 1, 31))
        )

        rrule = vevent["RRULE"]
        self.assertEqual(rrule["FREQ"], ["WEEKLY"])
        self.assertEqual(rrule["BYDAY"], ["MO", "WE"])
        # end of 31 Jan in New York (EST, UTC-5), expressed in UTC
        self.assertEqual(
            rrule["UNTIL"], [datetime(2030, 2, 1, 4, 59, 59, tzinfo=dt_timezone.utc)]
        )

    def test_weekly_booking_starts_on_the_first_matching_repeat_day(self):
        # Tuesday start, repeating Mon/Wed -> the first real occurrence is Wednesday 9th
        _, vevent = self._vevent(
            self._event(frequency="1,3", end_recur=date(2030, 1, 31))
        )

        self.assertEqual(vevent.decoded("DTSTART").replace(tzinfo=None), datetime(2030, 1, 9, 10, 0))
        self.assertEqual(vevent.decoded("DTEND").replace(tzinfo=None), datetime(2030, 1, 9, 10, 30))

    def test_daily_booking_repeats_on_all_seven_days(self):
        _, vevent = self._vevent(
            self._event(frequency="0,1,2,3,4,5,6", end_recur=date(2030, 1, 31))
        )

        self.assertEqual(
            vevent["RRULE"]["BYDAY"], ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]
        )

    def test_repeat_that_never_occurs_before_end_recur_is_a_one_off(self):
        # Tuesday start, Mondays only, ends Thursday -> no Monday ever falls in range
        _, vevent = self._vevent(
            self._event(frequency="1", end_recur=date(2030, 1, 10))
        )

        self.assertNotIn("RRULE", vevent)
        self.assertEqual(vevent.decoded("DTSTART").replace(tzinfo=None), datetime(2030, 1, 8, 10, 0))


@patch("dashboard.tasks.email_sender.delay")
class BookingConfirmationEmailTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person"
        )

    def _book(self, **overrides):
        payload = {
            "start_date": "2030-01-08",
            "start_time": "10:00:00",
            "end_date": "2030-01-08",
            "end_time": "10:30:00",
            "title": "Intro call",
            "email": "guest@example.com",
            "note": "Looking forward to it",
            "user_timezone": "America/New_York",
            "repeat_type": "no",
        }
        payload.update(overrides)
        # Emails are queued on commit; TestCase never commits, so run the callbacks here
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"/api/v1/event/{self.host.public_id}/book/",
                data=json.dumps(payload),
                content_type="application/json",
            )

    def _sent(self, mock_delay):
        """{recipient: (subject, template, context, attachments)} for each queued email."""
        return {
            call.args[1][0]: (call.args[0], call.args[2], call.args[3], call.args[4])
            for call in mock_delay.call_args_list
        }

    def test_booking_emails_the_guest_and_the_host(self, mock_delay):
        response = self._book()

        self.assertEqual(response.status_code, 201)
        sent = self._sent(mock_delay)
        self.assertEqual(set(sent), {"guest@example.com", "host@example.com"})
        self.assertEqual(sent["guest@example.com"][0], "Confirmed: Intro call")
        self.assertEqual(sent["host@example.com"][0], "New booking: Intro call")
        self.assertTrue(sent["guest@example.com"][1].endswith("booking_confirmation_guest.email.html"))
        self.assertTrue(sent["host@example.com"][1].endswith("booking_confirmation_host.email.html"))

    def test_both_emails_carry_the_ics_invite(self, mock_delay):
        self._book()

        event = Event.objects.get(user=self.host)
        for _, _, _, attachments in self._sent(mock_delay).values():
            [(filename, content, mimetype)] = attachments
            self.assertEqual(filename, "invite.ics")
            self.assertEqual(mimetype, "text/calendar; method=REQUEST; charset=UTF-8")
            vevent = Calendar.from_ical(content).walk("VEVENT")[0]
            self.assertEqual(vevent["UID"], f"{event.id}@metton")

    def test_guest_sees_their_timezone_and_host_sees_their_schedule_timezone(self, mock_delay):
        open_all_hours(Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="Europe/London", is_default=True
        ))

        self._book()

        sent = self._sent(mock_delay)
        self.assertEqual(
            sent["guest@example.com"][2]["when"],
            "Tuesday, 8 January 2030, 10:00 – 10:30 (America/New_York)",
        )
        self.assertEqual(
            sent["host@example.com"][2]["when"],
            "Tuesday, 8 January 2030, 15:00 – 15:30 (Europe/London)",
        )

    def test_host_without_a_schedule_sees_the_booking_timezone(self, mock_delay):
        self._book()

        self.assertEqual(
            self._sent(mock_delay)["host@example.com"][2]["when"],
            "Tuesday, 8 January 2030, 10:00 – 10:30 (America/New_York)",
        )

    def test_repeating_booking_describes_the_repeat_and_first_occurrence(self, mock_delay):
        self._book(repeat_type="weekly", days=["1", "3"], end_recur="2030-01-31")

        context = self._sent(mock_delay)["guest@example.com"][2]
        self.assertEqual(context["repeats"], "Every Monday, Wednesday until 31 January 2030")
        self.assertTrue(context["when"].startswith("Wednesday, 9 January 2030"))

    def test_rejected_booking_sends_no_email(self, mock_delay):
        self._book()
        mock_delay.reset_mock()

        response = self._book(start_time="10:15:00", end_time="10:45:00")

        self.assertEqual(response.status_code, 422)
        mock_delay.assert_not_called()

    def test_email_failure_does_not_fail_the_saved_booking(self, mock_delay):
        mock_delay.side_effect = ConnectionError("broker down")

        with self.assertLogs("event.utils", level="ERROR"):
            response = self._book()

        self.assertEqual(response.status_code, 201)
        self.assertTrue(Event.objects.filter(user=self.host).exists())


class EmailServiceAttachmentTests(TestCase):
    def test_attachments_are_added_to_the_sent_email(self):
        EmailService.push(
            subject="Confirmed: Intro call",
            recipients=["guest@example.com"],
            template="event/emails/booking_confirmation_guest.email.html",
            context={"host_name": "Host Person", "title": "Intro call"},
            attachments=[["invite.ics", "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n", "text/calendar"]],
        )

        [message] = mail.outbox
        self.assertEqual(message.to, ["guest@example.com"])
        self.assertEqual(message.attachments[0][0], "invite.ics")
        self.assertEqual(message.attachments[0][2], "text/calendar")
        self.assertEqual(message.alternatives[0][1], "text/html")

    def test_no_attachments_still_sends_html_email(self):
        EmailService.push(
            subject="Hello",
            recipients="guest@example.com",
            template="event/emails/booking_confirmation_guest.email.html",
            context={"host_name": "Host Person", "title": "Intro call"},
        )

        [message] = mail.outbox
        self.assertEqual(message.attachments, [])
        self.assertIn("Host Person", message.alternatives[0][0])


class RecurringBookingConflictTests(TestCase):
    # 2030-01-07 is a Monday, 2030-01-08 a Tuesday
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def _existing(self, **overrides):
        fields = {
            "user": self.host,
            "title": "Existing booking",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 1, 7),
            "start_time": time(10, 0),
            "end_date": date(2030, 1, 7),
            "end_time": time(10, 30),
            "timezone": "UTC",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def _conflicts(self, start_date, frequency="", end_recur=None, start="10:00", end="10:30"):
        return AvailabilityService.has_conflicting_booking(
            self.host,
            start_date,
            time.fromisoformat(start),
            start_date,
            time.fromisoformat(end),
            "UTC",
            frequency=frequency,
            end_recur=end_recur,
        )

    def test_later_occurrence_of_an_existing_weekly_booking_blocks_a_one_off(self):
        self._existing(frequency="1", end_recur=date(2030, 2, 28))

        # Three Mondays after the existing booking started
        self.assertTrue(self._conflicts(date(2030, 1, 28)))

    def test_existing_weekly_booking_does_not_block_its_off_days(self):
        self._existing(frequency="1", end_recur=date(2030, 2, 28))

        self.assertFalse(self._conflicts(date(2030, 1, 29)))  # Tuesday

    def test_existing_weekly_booking_blocks_its_end_recur_date(self):
        self._existing(frequency="1", end_recur=date(2030, 1, 28))

        self.assertTrue(self._conflicts(date(2030, 1, 28)))
        self.assertFalse(self._conflicts(date(2030, 2, 4)))

    def test_new_weekly_booking_clashing_on_a_later_occurrence_is_rejected(self):
        self._existing(start_date=date(2030, 1, 21), end_date=date(2030, 1, 21))

        self.assertTrue(
            self._conflicts(date(2030, 1, 7), frequency="1", end_recur=date(2030, 1, 31))
        )

    def test_new_weekly_booking_ignores_its_start_date_when_it_is_not_a_repeat_day(self):
        # Existing one-off on Tuesday 8th; new booking starts that Tuesday but only
        # repeats on Mondays, so it never actually occupies the 8th
        self._existing(start_date=date(2030, 1, 8), end_date=date(2030, 1, 8))

        self.assertFalse(
            self._conflicts(date(2030, 1, 8), frequency="1", end_recur=date(2030, 1, 31))
        )

    def test_two_weekly_bookings_on_different_days_do_not_clash(self):
        self._existing(frequency="1", end_recur=date(2030, 3, 31))

        self.assertFalse(
            self._conflicts(date(2030, 1, 8), frequency="2,4", end_recur=date(2030, 3, 31))
        )

    def test_api_rejects_a_one_off_on_a_later_occurrence_of_a_weekly_booking(self):
        self._existing(frequency="1", end_recur=date(2030, 2, 28))

        response = self.client.post(
            f"/api/v1/event/{self.host.public_id}/book/",
            data=json.dumps(
                {
                    "start_date": "2030-01-28",
                    "start_time": "10:00:00",
                    "end_date": "2030-01-28",
                    "end_time": "10:30:00",
                    "email": "guest@example.com",
                    "user_timezone": "UTC",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(Event.objects.filter(user=self.host).count(), 1)

    def test_available_slots_exclude_later_occurrences_of_a_weekly_booking(self):
        schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="UTC", is_default=True
        )
        ScheduleWeeklyHours.objects.create(
            schedule=schedule, day_of_week=MONDAY, start_time=time(9, 0), end_time=time(10, 0)
        )
        monday = _next_occurrence(MONDAY)
        # Started two weeks ago, so `monday` is only reached through the repeat
        self._existing(
            start_date=monday - timedelta(weeks=2),
            end_date=monday - timedelta(weeks=2),
            start_time=time(9, 0),
            end_time=time(9, 30),
            frequency=str(MONDAY),
            end_recur=monday + timedelta(weeks=4),
        )

        slots = AvailabilityService.get_available_slots(
            schedule, monday, monday, duration_minutes=30
        )

        self.assertEqual([(slot["start"].hour, slot["start"].minute) for slot in slots], [(9, 30)])


class CalendarEventDataTests(TestCase):
    def test_end_recur_is_sent_as_the_day_after_because_fullcalendar_excludes_it(self):
        host = User.objects.create_user(email="host@example.com", password="password123")
        event = Event.objects.create(
            user=host,
            title="Weekly",
            type=EventTypes.PUBLIC.value,
            start_date=date(2030, 1, 7),
            start_time=time(10, 0),
            end_date=date(2030, 1, 7),
            end_time=time(10, 30),
            timezone="UTC",
            frequency="1",
            end_recur=date(2030, 1, 28),
        )

        [data] = EventService.prep_event_data([event])

        self.assertEqual(data["endRecur"], date(2030, 1, 29))


class EventUtcInstantsTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")

    def _event(self, **overrides):
        fields = {
            "user": self.host,
            "title": "Call",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 7, 1),
            "start_time": time(10, 0),
            "end_date": date(2030, 7, 1),
            "end_time": time(10, 30),
            "timezone": "Europe/London",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def test_saves_the_utc_instants_for_the_local_time(self):
        event = self._event()

        # London is on summer time (UTC+1) on 1 July
        self.assertEqual(event.start_at, datetime(2030, 7, 1, 9, 0, tzinfo=dt_timezone.utc))
        self.assertEqual(event.end_at, datetime(2030, 7, 1, 9, 30, tzinfo=dt_timezone.utc))

    def test_uses_the_offset_in_force_on_that_date(self):
        winter = self._event(start_date=date(2030, 1, 7), end_date=date(2030, 1, 7))

        self.assertEqual(winter.start_at, datetime(2030, 1, 7, 10, 0, tzinfo=dt_timezone.utc))

    def test_a_rescheduled_booking_gets_new_instants(self):
        event = self._event()
        event.start_date = event.end_date = date(2030, 7, 2)
        event.start_time = time(15, 0)
        event.end_time = time(15, 30)
        event.timezone = "Asia/Tokyo"
        event.save()

        event.refresh_from_db()
        self.assertEqual(event.start_at, datetime(2030, 7, 2, 6, 0, tzinfo=dt_timezone.utc))

    def test_saving_only_some_fields_still_keeps_the_instants_in_step(self):
        event = self._event()
        event.start_time = time(11, 0)
        event.save(update_fields=["start_time"])

        event.refresh_from_db()
        self.assertEqual(event.start_at, datetime(2030, 7, 1, 10, 0, tzinfo=dt_timezone.utc))

    def test_a_blank_or_unknown_timezone_is_read_as_utc(self):
        self.assertEqual(self._event(timezone="").start_at.hour, 10)
        self.assertEqual(self._event(timezone="Mars/Olympus").start_at.hour, 10)

    def test_range_lookup_finds_a_booking_whose_local_date_differs_from_utc(self):
        # 00:30 on 8 July in Tokyo is 15:30 UTC on 7 July: its local date is the 8th
        self._event(
            start_date=date(2030, 7, 8),
            end_date=date(2030, 7, 8),
            start_time=time(0, 30),
            end_time=time(1, 0),
            timezone="Asia/Tokyo",
        )

        found = AvailabilityService.public_bookings_in_range(
            self.host, date(2030, 7, 8), date(2030, 7, 8)
        )

        self.assertEqual(found.count(), 1)

    def test_range_lookup_leaves_out_bookings_well_outside_the_range(self):
        self._event(start_date=date(2030, 7, 20), end_date=date(2030, 7, 20))

        found = AvailabilityService.public_bookings_in_range(
            self.host, date(2030, 7, 8), date(2030, 7, 10)
        )

        self.assertEqual(found.count(), 0)

    def test_backfill_migration_fills_existing_rows(self):
        event = self._event()
        Event.objects.filter(pk=event.pk).update(start_at=datetime(2000, 1, 1, tzinfo=dt_timezone.utc))
        migration = importlib.import_module("event.migrations.0005_event_start_at_end_at")

        migration.backfill_utc_instants(real_apps, None)

        event.refresh_from_db()
        self.assertEqual(event.start_at, datetime(2030, 7, 1, 9, 0, tzinfo=dt_timezone.utc))


class UpcomingBookingsViewTests(APITestCase):
    url = "/api/v1/event/calendar/upcoming/"

    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        self.client.force_authenticate(user=self.host)
        self.today = timezone.now().date()

    def _booking(self, days_ahead, hour=10, user=None, **overrides):
        day = self.today + timedelta(days=days_ahead)
        fields = {
            "user": user or self.host,
            "title": f"Call +{days_ahead}",
            "type": EventTypes.PUBLIC.value,
            "start_date": day,
            "start_time": time(hour, 0),
            "end_date": day,
            "end_time": time(hour, 30),
            "timezone": "UTC",
            "attendees": "guest@example.com",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def _titles(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return [b["title"] for b in response.json()["data"]["bookings"]]

    def test_lists_bookings_in_date_order_including_pending(self):
        self._booking(9)
        self._booking(3, status=BookingStatus.PENDING.value)
        self._booking(5)

        self.assertEqual(self._titles(), ["Call +3", "Call +5", "Call +9"])

    def test_booking_next_week_appears_without_choosing_a_range(self):
        self._booking(8)

        self.assertEqual(self._titles(), ["Call +8"])

    def test_repeating_booking_appears_once_with_its_next_occurrence(self):
        start = self.today + timedelta(days=2)
        weekly = self._booking(
            2,
            frequency=str((start.weekday() + 1) % 7),  # its own weekday, Sun=0
            end_recur=self.today + timedelta(days=60),
            title="Weekly",
        )

        response = self.client.get(self.url)
        bookings = response.json()["data"]["bookings"]

        self.assertEqual([b["booking_id"] for b in bookings], [str(weekly.id)])
        self.assertTrue(bookings[0]["is_recurring"])
        self.assertEqual(
            bookings[0]["start"][:10], (self.today + timedelta(days=2)).isoformat()
        )

    def test_repeating_booking_says_which_days_and_until_when(self):
        until = self.today + timedelta(days=60)
        self._booking(2, frequency="1,3", end_recur=until)

        [booking] = self.client.get(self.url).json()["data"]["bookings"]

        self.assertEqual(booking["repeat_days"], [1, 3])
        self.assertEqual(booking["repeat_until"], until.isoformat())

    def test_one_off_booking_has_no_repeat_details(self):
        self._booking(2)

        [booking] = self.client.get(self.url).json()["data"]["bookings"]

        self.assertEqual(booking["repeat_days"], [])
        self.assertIsNone(booking["repeat_until"])

    def test_repeating_booking_skips_occurrences_already_over(self):
        # Started 10 days ago, repeats weekly: the next date is within the coming week
        self._booking(-10, frequency="1", end_recur=self.today + timedelta(days=30))

        [booking] = self.client.get(self.url).json()["data"]["bookings"]

        start = datetime.fromisoformat(booking["start"].replace("Z", "+00:00"))
        self.assertGreater(start, timezone.now())
        self.assertLessEqual(start.date(), self.today + timedelta(days=7))

    def test_excludes_declined_cancelled_and_past_bookings(self):
        self._booking(1, status=BookingStatus.DECLINED.value)
        self._booking(2, status=BookingStatus.CANCELLED.value)
        self._booking(-2)
        self._booking(4)

        self.assertEqual(self._titles(), ["Call +4"])

    def test_excludes_other_hosts_bookings(self):
        other = User.objects.create_user(email="other@example.com", password="password123")
        self._booking(1, user=other)

        self.assertEqual(self._titles(), [])

    def test_limit_caps_the_list(self):
        for days in (1, 2, 3):
            self._booking(days)

        self.assertEqual(self._titles(limit=2), ["Call +1", "Call +2"])

    def test_rejects_a_bad_limit(self):
        for bad in ("0", "abc", "500"):
            self.assertEqual(self.client.get(self.url, {"limit": bad}).status_code, 422)

    def test_requires_sign_in(self):
        self.client.force_authenticate(user=None)

        self.assertEqual(self.client.get(self.url).status_code, 401)


class CalendarViewTests(APITestCase):
    # 2030-01-07 is a Monday
    url = "/api/v1/event/calendar/"

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.host)

    def _booking(self, user=None, **overrides):
        fields = {
            "user": user or self.host,
            "title": "Intro call",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 1, 8),
            "start_time": time(10, 0),
            "end_date": date(2030, 1, 8),
            "end_time": time(10, 30),
            "timezone": "UTC",
            "attendees": "guest@example.com",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def _get(self, start="2030-01-07", end="2030-01-13"):
        return self.client.get(self.url, {"start": start, "end": end})

    def _bookings(self, **params):
        return self._get(**params).json()["data"]["bookings"]

    def _schedule(self, tz="UTC"):
        schedule = Schedule.objects.create(
            user=self.host, name="Working hours", timezone=tz, is_default=True
        )
        # Mon-Fri 09:00-17:00 (0=Sunday)
        for day in range(1, 6):
            ScheduleWeeklyHours.objects.create(
                schedule=schedule, day_of_week=day, start_time=time(9), end_time=time(17)
            )
        return schedule

    def _working_hours(self, **params):
        return self._get(**params).json()["data"]["working_hours"]

    def test_working_hours_follow_the_weekly_pattern_in_utc(self):
        self._schedule(tz="America/New_York")

        windows = self._working_hours(start="2030-01-07", end="2030-01-07")

        # The range is Mon 7th; the endpoint adds a slack day either side (Sun 6th is closed, Tue 8th is open)
        self.assertEqual(
            [w["start"] for w in windows],
            ["2030-01-07T14:00:00Z", "2030-01-08T14:00:00Z"],
        )
        self.assertEqual(windows[0]["end"], "2030-01-07T22:00:00Z")

    def test_override_blocks_a_day_or_replaces_its_hours(self):
        schedule = self._schedule()
        ScheduleOverride.objects.create(schedule=schedule, date=date(2030, 1, 8), is_unavailable=True)
        ScheduleOverride.objects.create(
            schedule=schedule, date=date(2030, 1, 9), is_unavailable=False,
            start_time=time(12), end_time=time(14),
        )

        windows = self._working_hours(start="2030-01-07", end="2030-01-09")

        starts = {w["start"]: w["end"] for w in windows}
        self.assertNotIn("2030-01-08T09:00:00Z", starts)
        self.assertEqual(starts["2030-01-09T12:00:00Z"], "2030-01-09T14:00:00Z")

    def test_no_schedule_means_no_working_hours(self):
        self.assertEqual(self._working_hours(), [])

    def test_returns_bookings_in_range_as_utc_times(self):
        self._booking(timezone="America/New_York")

        response = self._get()

        self.assertEqual(response.status_code, 200)
        [booking] = response.json()["data"]["bookings"]
        self.assertEqual(booking["title"], "Intro call")
        self.assertEqual(booking["start"], "2030-01-08T15:00:00Z")
        self.assertEqual(booking["end"], "2030-01-08T15:30:00Z")
        self.assertEqual(booking["attendees"], ["guest@example.com"])
        self.assertFalse(booking["is_recurring"])

    def test_repeating_booking_appears_once_per_occurrence_in_range(self):
        # Started weeks earlier and repeats Mondays and Wednesdays
        booking = self._booking(
            start_date=date(2029, 12, 3),
            end_date=date(2029, 12, 3),
            frequency="1,3",
            end_recur=date(2030, 3, 31),
        )

        bookings = self._bookings()

        # Mon 14th is the extra day of slack past `end` that the endpoint always includes
        self.assertEqual(
            [entry["start"] for entry in bookings],
            ["2030-01-07T10:00:00Z", "2030-01-09T10:00:00Z", "2030-01-14T10:00:00Z"],
        )
        self.assertTrue(all(entry["booking_id"] == str(booking.id) for entry in bookings))
        self.assertTrue(all(entry["is_recurring"] for entry in bookings))
        self.assertEqual(len({entry["id"] for entry in bookings}), 3)

    def test_repeating_booking_stops_after_end_recur(self):
        self._booking(
            start_date=date(2029, 12, 3),
            end_date=date(2029, 12, 3),
            frequency="1,3",
            end_recur=date(2030, 1, 7),
        )

        self.assertEqual(
            [entry["start"] for entry in self._bookings()], ["2030-01-07T10:00:00Z"]
        )

    def test_excludes_bookings_outside_the_range(self):
        self._booking(start_date=date(2030, 2, 1), end_date=date(2030, 2, 1))

        self.assertEqual(self._bookings(), [])

    def test_excludes_other_users_bookings_and_non_public_events(self):
        other = User.objects.create_user(email="other@example.com", password="password123")
        self._booking(user=other)
        self._booking(type=EventTypes.BUSINESS_HOURS.value)

        self.assertEqual(self._bookings(), [])

    def test_unavailable_override_is_a_full_day_in_the_schedule_timezone(self):
        schedule = Schedule.objects.create(
            user=self.host, name="Working Hours", timezone="Europe/Berlin", is_default=True
        )
        ScheduleOverride.objects.create(schedule=schedule, date=date(2030, 1, 9), is_unavailable=True)
        # Custom hours are not a closed day
        ScheduleOverride.objects.create(
            schedule=schedule,
            date=date(2030, 1, 10),
            is_unavailable=False,
            start_time=time(9, 0),
            end_time=time(12, 0),
        )

        unavailable = self._get().json()["data"]["unavailable"]

        # Berlin is UTC+1 in January
        self.assertEqual(
            unavailable,
            [
                {
                    "date": "2030-01-09",
                    "start": "2030-01-08T23:00:00Z",
                    "end": "2030-01-09T23:00:00Z",
                }
            ],
        )

    def test_no_schedule_means_no_unavailable_days(self):
        self.assertEqual(self._get().json()["data"]["unavailable"], [])

    def test_invalid_or_reversed_dates_return_422(self):
        self.assertEqual(self._get(start="nope").status_code, 422)
        self.assertEqual(self._get(start="2030-01-13", end="2030-01-07").status_code, 422)

    def test_range_longer_than_a_year_returns_422(self):
        self.assertEqual(self._get(start="2030-01-01", end="2031-06-01").status_code, 422)

    def test_requires_authentication(self):
        self.client.force_authenticate(user=None)

        self.assertEqual(self._get().status_code, 401)


@patch("dashboard.tasks.email_sender.delay")
class BookingApprovalTests(APITestCase):
    """requires_approval on the host's booking rules: bookings start PENDING and the host
    accepts or declines them."""

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person"
        )
        self.other_host = User.objects.create_user(
            email="other@example.com", password="password123"
        )
        schedule = open_all_hours(ScheduleService.get_or_create_default_for_user(self.host))
        ScheduleService.update_booking_rules(schedule, requires_approval=True)

    def _book(self, **overrides):
        payload = {
            "start_date": "2030-01-08",
            "start_time": "10:00:00",
            "end_date": "2030-01-08",
            "end_time": "10:30:00",
            "title": "Intro call",
            "email": "guest@example.com",
            "user_timezone": "UTC",
            "repeat_type": "no",
        }
        payload.update(overrides)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"/api/v1/event/{self.host.public_id}/book/",
                data=json.dumps(payload),
                content_type="application/json",
            )

    def _decide(self, booking, action, user=None):
        self.client.force_authenticate(user=user or self.host)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"/api/v1/event/bookings/{booking.id}/{action}/")

    def _pending(self):
        self._book()
        return Event.objects.get(user=self.host)

    def test_booking_starts_pending_and_emails_a_request_not_a_confirmation(self, mock_delay):
        response = self._book()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["data"]["booking"]["status"], "pending")
        subjects = {call.args[1][0]: call.args[0] for call in mock_delay.call_args_list}
        self.assertEqual(subjects["guest@example.com"], "Request received: Intro call")
        self.assertEqual(subjects["host@example.com"], "Booking request: Intro call")
        # No invite until it's accepted
        for call in mock_delay.call_args_list:
            self.assertEqual(len(call.args), 4)

    def test_booking_is_confirmed_straight_away_without_the_rule(self, mock_delay):
        ScheduleService.update_booking_rules(
            ScheduleService.get_default_for_user(self.host), requires_approval=False
        )

        self._book()

        self.assertEqual(Event.objects.get(user=self.host).status, "confirmed")

    def test_pending_booking_does_not_block_the_slot(self, mock_delay):
        self._book()

        second = self._book(email="other-guest@example.com")

        self.assertEqual(second.status_code, 201)

    def test_accepting_confirms_and_sends_the_invite(self, mock_delay):
        booking = self._pending()
        mock_delay.reset_mock()

        response = self._decide(booking, "accept")

        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CONFIRMED.value)
        subjects = {call.args[1][0]: call.args[0] for call in mock_delay.call_args_list}
        self.assertEqual(subjects["guest@example.com"], "Confirmed: Intro call")
        for call in mock_delay.call_args_list:
            self.assertEqual(len(call.args), 5)

    def test_accepted_booking_blocks_the_slot(self, mock_delay):
        booking = self._pending()
        self._decide(booking, "accept")

        self.client.force_authenticate(user=None)
        response = self._book(email="late-guest@example.com")

        self.assertEqual(response.status_code, 422)

    def test_accepting_fails_if_the_slot_was_taken_meanwhile(self, mock_delay):
        second = self._pending()
        Event.objects.create(
            user=self.host,
            start_date=second.start_date,
            start_time=second.start_time,
            end_date=second.end_date,
            end_time=second.end_time,
            timezone="UTC",
            attendees="first@example.com",
        )

        response = self._decide(second, "accept")

        self.assertEqual(response.status_code, 422)
        second.refresh_from_db()
        self.assertEqual(second.status, BookingStatus.PENDING.value)

    def test_accepting_declines_other_requests_for_that_time(self, mock_delay):
        booking = self._pending()
        self._book(email="rival@example.com", start_time="10:15:00", end_time="10:45:00")
        self._book(email="later@example.com", start_time="11:00:00", end_time="11:30:00")
        mock_delay.reset_mock()

        self._decide(booking, "accept")

        statuses = dict(Event.objects.values_list("attendees", "status"))
        self.assertEqual(statuses["rival@example.com"], BookingStatus.DECLINED.value)
        self.assertEqual(statuses["later@example.com"], BookingStatus.PENDING.value)
        [declined] = [
            call for call in mock_delay.call_args_list if call.args[1] == ["rival@example.com"]
        ]
        self.assertEqual(declined.args[0], "Declined: Intro call")
        self.assertIn("That time has been taken", declined.args[3]["message"])

    def test_a_guest_who_asked_twice_is_not_also_told_no(self, mock_delay):
        booking = self._pending()
        self._book()
        mock_delay.reset_mock()

        self._decide(booking, "accept")

        self.assertEqual(
            Event.objects.filter(status=BookingStatus.DECLINED.value).count(), 1
        )
        subjects = [call.args[0] for call in mock_delay.call_args_list]
        self.assertNotIn("Declined: Intro call", subjects)

    def test_other_requests_stay_when_a_slot_takes_several_bookings(self, mock_delay):
        ScheduleService.update_booking_rules(
            ScheduleService.get_default_for_user(self.host), allow_multiple_per_slot=True
        )
        booking = self._pending()
        self._book(email="second@example.com")

        self._decide(booking, "accept")

        self.assertEqual(
            Event.objects.get(attendees="second@example.com").status,
            BookingStatus.PENDING.value,
        )

    def test_declining_emails_the_guest_and_frees_the_calendar(self, mock_delay):
        booking = self._pending()
        mock_delay.reset_mock()

        response = self._decide(booking, "decline")

        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.DECLINED.value)
        [call] = mock_delay.call_args_list
        self.assertEqual(call.args[0], "Declined: Intro call")
        self.assertEqual(call.args[1], ["guest@example.com"])

        calendar = self.client.get(
            "/api/v1/event/calendar/", {"start": "2030-01-07", "end": "2030-01-13"}
        )
        self.assertEqual(calendar.json()["data"]["bookings"], [])

    def test_a_decided_booking_cannot_be_decided_again(self, mock_delay):
        booking = self._pending()
        self._decide(booking, "decline")

        self.assertEqual(self._decide(booking, "accept").status_code, 409)
        self.assertEqual(self._decide(booking, "decline").status_code, 409)

    def test_only_the_host_can_decide(self, mock_delay):
        booking = self._pending()

        response = self._decide(booking, "accept", user=self.other_host)

        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING.value)

    def test_deciding_requires_login(self, mock_delay):
        booking = self._pending()
        self.client.force_authenticate(user=None)

        response = self.client.post(f"/api/v1/event/bookings/{booking.id}/accept/")

        self.assertEqual(response.status_code, 401)

    def test_calendar_shows_pending_bookings_with_their_status(self, mock_delay):
        self._pending()
        self.client.force_authenticate(user=self.host)

        response = self.client.get(
            "/api/v1/event/calendar/", {"start": "2030-01-07", "end": "2030-01-13"}
        )

        [booking] = response.json()["data"]["bookings"]
        self.assertEqual(booking["status"], "pending")

    def test_requires_approval_can_be_set_on_the_schedule(self, mock_delay):
        self.client.force_authenticate(user=self.host)

        response = self.client.patch(
            "/api/v1/event/schedule/",
            {"booking_rules": {"requires_approval": False}},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        rules = response.json()["data"]["schedule"]["booking_rules"]
        self.assertFalse(rules["requires_approval"])


@patch("dashboard.tasks.email_sender.delay")
class LegacyBookingApprovalTests(TestCase):
    """The old server-rendered /meet/<id>/book route must follow the host's approval rule
    too, or guests could skip it."""

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def _book(self):
        tomorrow = date.today() + timedelta(days=1)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"/meet/{self.host.public_id}/book",
                data=json.dumps(
                    {
                        "start_date": str(tomorrow),
                        "start_time": "10:00",
                        "end_date": str(tomorrow),
                        "end_time": "10:30",
                        "frequencies": "['no']",
                        "title": "Intro call",
                        "email": "guest@example.com",
                        "note": "Looking forward to it",
                        "user_timezone": "UTC",
                    }
                ),
                content_type="application/json",
            )

    def test_booking_is_pending_when_the_host_requires_approval(self, mock_delay):
        ScheduleService.update_booking_rules(
            ScheduleService.get_or_create_default_for_user(self.host),
            requires_approval=True,
        )

        response = self._book()

        self.assertEqual(response.status_code, 200)
        event = Event.objects.get(user=self.host)
        self.assertEqual(event.status, BookingStatus.PENDING.value)
        self.assertEqual(event.attendees, "guest@example.com")
        subjects = {call.args[1][0]: call.args[0] for call in mock_delay.call_args_list}
        self.assertEqual(subjects["guest@example.com"], "Request received: Intro call")

    def test_booking_is_confirmed_and_emailed_without_the_rule(self, mock_delay):
        response = self._book()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Event.objects.get(user=self.host).status, "confirmed")
        subjects = {call.args[1][0]: call.args[0] for call in mock_delay.call_args_list}
        self.assertEqual(subjects["guest@example.com"], "Confirmed: Intro call")


@patch("dashboard.tasks.email_sender.delay")
class BookingSignalTests(TestCase):
    """Booking lifecycle signals: sent after commit, one per event, and a failing receiver
    can't undo a saved booking."""

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )
        open_all_hours(ScheduleService.get_or_create_default_for_user(self.host))
        self.received = []

    def _listen(self, signal):
        def receiver(sender, booking, **kwargs):
            self.received.append((signal, booking.pk, booking.status))

        signal.connect(receiver, weak=False)
        self.addCleanup(signal.disconnect, receiver)
        return receiver

    def _data(self):
        tomorrow = date.today() + timedelta(days=1)
        return {
            "repeat_type": "none",
            "start_date": tomorrow,
            "start_time": time(10, 0),
            "end_date": tomorrow,
            "end_time": time(10, 30),
            "user_timezone": "UTC",
            "email": "guest@example.com",
            "title": "Intro call",
        }

    def _approval(self, required):
        ScheduleService.update_booking_rules(
            ScheduleService.get_or_create_default_for_user(self.host),
            requires_approval=required,
        )

    def test_creating_a_booking_sends_booking_created_once_it_has_committed(self, mock_delay):
        self._approval(False)
        self._listen(booking_created)

        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            booking = BookingService.create_booking(self.host, self._data())
        self.assertEqual(self.received, [])  # nothing yet: the transaction hasn't committed

        for callback in callbacks:
            callback()

        self.assertEqual(self.received, [(booking_created, booking.pk, "confirmed")])

    def test_accepting_and_declining_send_their_own_signals(self, mock_delay):
        self._approval(True)
        self._listen(booking_accepted)
        self._listen(booking_declined)
        with self.captureOnCommitCallbacks(execute=True):
            first = BookingService.create_booking(self.host, self._data())
            second_data = {**self._data(), "start_time": time(12, 0), "end_time": time(12, 30)}
            second = BookingService.create_booking(self.host, second_data)

        with self.captureOnCommitCallbacks(execute=True):
            BookingService.accept_booking(first)
            BookingService.decline_booking(second)

        self.assertEqual(
            self.received,
            [
                (booking_accepted, first.pk, "confirmed"),
                (booking_declined, second.pk, "declined"),
            ],
        )

    def test_the_email_receiver_sends_a_request_for_pending_and_a_confirmation_otherwise(
        self, mock_delay
    ):
        self._approval(True)
        with self.captureOnCommitCallbacks(execute=True):
            BookingService.create_booking(self.host, self._data())

        subjects = {call.args[0] for call in mock_delay.call_args_list}
        self.assertEqual(subjects, {"Request received: Intro call", "Booking request: Intro call"})

    def test_a_failing_receiver_does_not_undo_the_booking_or_stop_the_others(self, mock_delay):
        self._approval(False)

        def broken(sender, booking, **kwargs):
            raise RuntimeError("webhook down")

        booking_created.connect(broken, weak=False)
        self.addCleanup(booking_created.disconnect, broken)
        self._listen(booking_created)

        with self.assertLogs("event.services.booking_service", level="ERROR"):
            with self.captureOnCommitCallbacks(execute=True):
                booking = BookingService.create_booking(self.host, self._data())

        self.assertTrue(Event.objects.filter(pk=booking.pk).exists())
        self.assertEqual(len(self.received), 1)  # the other receiver still ran


@patch("dashboard.tasks.email_sender.delay")
class BookingCancelRescheduleTests(APITestCase):
    """Cancel (host or guest) and reschedule (guest) a booking. 2030-01-08 is a Tuesday."""

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person"
        )
        self.other_host = User.objects.create_user(
            email="other@example.com", password="password123"
        )
        open_all_hours(ScheduleService.get_or_create_default_for_user(self.host))

    def _booking(self, host=None, **overrides):
        fields = {
            "user": host or self.host,
            "title": "Intro call",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 1, 8),
            "start_time": time(10, 0),
            "end_date": date(2030, 1, 8),
            "end_time": time(10, 30),
            "timezone": "UTC",
            "attendees": "guest@example.com",
            "status": "confirmed",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def _token(self, booking):
        return BookingManageService.make_token(booking)

    def _manage(self, booking, suffix=""):
        return f"/api/v1/event/manage/{self._token(booking)}/{suffix}"

    def _new_time(self, **overrides):
        data = {
            "start_date": "2030-01-09",
            "start_time": "14:00:00",
            "end_date": "2030-01-09",
            "end_time": "14:30:00",
            "user_timezone": "UTC",
        }
        data.update(overrides)
        return data

    def _post(self, url, data=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(url, data or {}, format="json")

    # -- the signed link ------------------------------------------------------------

    def test_a_token_leads_back_to_its_booking(self, mock_delay):
        booking = self._booking()

        found = BookingManageService.booking_for_token(self._token(booking))

        self.assertEqual(found.pk, booking.pk)

    def test_a_tampered_expired_or_orphaned_token_is_rejected(self, mock_delay):
        booking = self._booking()
        token = self._token(booking)

        with self.assertRaises(InvalidBookingLinkError):
            BookingManageService.booking_for_token(token[:-2] + "xx")
        with self.assertRaises(InvalidBookingLinkError):
            BookingManageService.booking_for_token("not-a-token")
        with patch.object(BookingManageService, "MAX_AGE_SECONDS", -1):
            with self.assertRaises(InvalidBookingLinkError):
                BookingManageService.booking_for_token(token)

        orphan = self._token(booking)
        booking.delete()
        with self.assertRaises(InvalidBookingLinkError):
            BookingManageService.booking_for_token(orphan)

    def test_a_token_for_another_purpose_is_rejected(self, mock_delay):
        from django.core import signing

        booking = self._booking()
        forged = signing.dumps(str(booking.id), salt="something.else")

        with self.assertRaises(InvalidBookingLinkError):
            BookingManageService.booking_for_token(forged)

    def test_the_guest_confirmation_email_carries_the_manage_link(self, mock_delay):
        booking = self._booking(status="pending")
        with self.settings(FRONTEND_BASE_URL="https://app.example.com/"):
            with self.captureOnCommitCallbacks(execute=True):
                BookingService.accept_booking(booking)

        by_recipient = {call.args[1][0]: call.args[3] for call in mock_delay.call_args_list}
        self.assertTrue(
            by_recipient["guest@example.com"]["manage_url"].startswith(
                "https://app.example.com/manage/"
            )
        )
        self.assertNotIn("manage_url", by_recipient["host@example.com"])

    def test_guest_can_look_up_their_booking_by_link(self, mock_delay):
        booking = self._booking()

        response = self.client.get(self._manage(booking))

        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]["booking"]
        self.assertEqual(data["host_name"], "Host Person")
        self.assertEqual(data["host_public_id"], self.host.public_id)
        self.assertEqual(data["start"], "2030-01-08T10:00:00Z")
        self.assertTrue(data["can_cancel"])
        self.assertTrue(data["can_reschedule"])

    def test_a_bad_link_is_a_404(self, mock_delay):
        response = self.client.get("/api/v1/event/manage/garbage/")

        self.assertEqual(response.status_code, 404)

    def test_a_repeating_booking_can_be_cancelled_but_not_rescheduled_by_the_guest(
        self, mock_delay
    ):
        booking = self._booking(frequency="2", end_recur=date(2030, 3, 5))

        data = self.client.get(self._manage(booking)).json()["data"]["booking"]

        self.assertTrue(data["is_recurring"])
        self.assertTrue(data["can_cancel"])
        self.assertFalse(data["can_reschedule"])

    # -- cancelling -----------------------------------------------------------------

    def test_host_cancels_their_booking_and_both_sides_are_emailed(self, mock_delay):
        booking = self._booking()
        self.client.force_authenticate(user=self.host)

        response = self._post(f"/api/v1/event/bookings/{booking.id}/cancel/")

        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "cancelled")
        self.assertEqual(booking.revision, 1)
        calls = {call.args[1][0]: call for call in mock_delay.call_args_list}
        self.assertEqual(set(calls), {"guest@example.com", "host@example.com"})
        self.assertIn("Host Person has cancelled", calls["guest@example.com"].args[3]["message"])
        self.assertEqual(calls["host@example.com"].args[3]["message"], "You cancelled this booking.")

    def test_cancelling_sends_a_calendar_cancel_that_replaces_the_invite(self, mock_delay):
        booking = self._booking()
        self.client.force_authenticate(user=self.host)

        self._post(f"/api/v1/event/bookings/{booking.id}/cancel/")

        filename, ics, mimetype = mock_delay.call_args_list[0].args[4][0]
        calendar = Calendar.from_ical(ics)
        vevent = calendar.walk("VEVENT")[0]
        self.assertEqual(calendar["METHOD"], "CANCEL")
        self.assertEqual(str(vevent["STATUS"]), "CANCELLED")
        self.assertEqual(str(vevent["UID"]), f"{booking.id}@metton")
        self.assertEqual(int(vevent["SEQUENCE"]), 1)
        self.assertIn("method=CANCEL", mimetype)

    def test_cancelling_a_pending_booking_sends_no_invite_cancel(self, mock_delay):
        booking = self._booking(status="pending")
        self.client.force_authenticate(user=self.host)

        self._post(f"/api/v1/event/bookings/{booking.id}/cancel/")

        for call in mock_delay.call_args_list:
            self.assertIsNone(call.args[4])

    def test_a_host_cannot_cancel_someone_elses_booking(self, mock_delay):
        booking = self._booking(host=self.other_host)
        self.client.force_authenticate(user=self.host)

        response = self._post(f"/api/v1/event/bookings/{booking.id}/cancel/")

        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")

    def test_cancelling_needs_a_login(self, mock_delay):
        booking = self._booking()

        response = self.client.post(f"/api/v1/event/bookings/{booking.id}/cancel/")

        self.assertEqual(response.status_code, 401)

    def test_guest_cancels_through_their_link_and_the_host_is_told(self, mock_delay):
        booking = self._booking()

        response = self._post(self._manage(booking, "cancel/"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["booking"]["status"], "cancelled")
        calls = {call.args[1][0]: call for call in mock_delay.call_args_list}
        self.assertEqual(calls["guest@example.com"].args[3]["message"], "You cancelled this booking.")
        self.assertIn("guest@example.com cancelled", calls["host@example.com"].args[3]["message"])

    def test_cancelling_twice_is_a_conflict_and_sends_no_more_email(self, mock_delay):
        booking = self._booking()
        self._post(self._manage(booking, "cancel/"))
        mock_delay.reset_mock()

        response = self._post(self._manage(booking, "cancel/"))

        self.assertEqual(response.status_code, 409)
        mock_delay.assert_not_called()

    def test_a_declined_booking_cannot_be_cancelled(self, mock_delay):
        booking = self._booking(status="declined")

        response = self._post(self._manage(booking, "cancel/"))

        self.assertEqual(response.status_code, 409)

    def test_a_booking_that_has_started_cannot_be_cancelled(self, mock_delay):
        booking = self._booking(start_date=date(2020, 1, 7), end_date=date(2020, 1, 7))

        response = self._post(self._manage(booking, "cancel/"))

        self.assertEqual(response.status_code, 422)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")

    def test_a_cancelled_booking_frees_its_slot_and_leaves_the_calendar(self, mock_delay):
        booking = self._booking()
        self.client.force_authenticate(user=self.host)
        self._post(f"/api/v1/event/bookings/{booking.id}/cancel/")

        calendar = self.client.get(
            "/api/v1/event/calendar/", {"start": "2030-01-07", "end": "2030-01-13"}
        )
        again = BookingService.create_booking(
            self.host,
            {
                "repeat_type": "no",
                "start_date": date(2030, 1, 8),
                "start_time": time(10, 0),
                "end_date": date(2030, 1, 8),
                "end_time": time(10, 30),
                "user_timezone": "UTC",
                "email": "someone@example.com",
            },
        )

        self.assertEqual(calendar.json()["data"]["bookings"], [])
        self.assertEqual(again.status, "confirmed")

    def test_cancelling_a_repeating_booking_cancels_the_whole_series(self, mock_delay):
        booking = self._booking(frequency="2", end_recur=date(2030, 3, 5))

        response = self._post(self._manage(booking, "cancel/"))

        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "cancelled")

    # -- rescheduling ---------------------------------------------------------------

    def test_guest_moves_a_booking_and_both_sides_get_an_updated_invite(self, mock_delay):
        booking = self._booking()

        response = self._post(self._manage(booking, "reschedule/"), self._new_time())

        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual((booking.start_date, booking.start_time), (date(2030, 1, 9), time(14, 0)))
        self.assertEqual(booking.status, "confirmed")
        self.assertEqual(booking.revision, 1)
        calls = {call.args[1][0]: call for call in mock_delay.call_args_list}
        self.assertEqual(set(calls), {"guest@example.com", "host@example.com"})
        _, ics, mimetype = calls["guest@example.com"].args[4][0]
        vevent = Calendar.from_ical(ics).walk("VEVENT")[0]
        self.assertEqual(str(vevent["UID"]), f"{booking.id}@metton")  # same UID: replaces the old
        self.assertEqual(int(vevent["SEQUENCE"]), 1)
        self.assertEqual(vevent["DTSTART"].dt.hour, 14)
        self.assertIn("method=REQUEST", mimetype)
        self.assertIn("manage_url", calls["guest@example.com"].args[3])

    def test_the_booking_may_move_onto_part_of_its_own_old_slot(self, mock_delay):
        booking = self._booking()

        response = self._post(
            self._manage(booking, "reschedule/"),
            self._new_time(
                start_date="2030-01-08", start_time="10:15:00", end_date="2030-01-08", end_time="10:45:00"
            ),
        )

        self.assertEqual(response.status_code, 200)

    def test_moving_onto_another_booking_is_a_clash(self, mock_delay):
        booking = self._booking()
        self._booking(
            start_date=date(2030, 1, 9),
            end_date=date(2030, 1, 9),
            start_time=time(14, 0),
            end_time=time(14, 30),
            attendees="someone@example.com",
        )

        response = self._post(self._manage(booking, "reschedule/"), self._new_time())

        self.assertEqual(response.status_code, 422)
        booking.refresh_from_db()
        self.assertEqual(booking.start_date, date(2030, 1, 8))
        mock_delay.assert_not_called()

    def test_a_booking_that_needs_approval_goes_back_to_pending_when_moved(self, mock_delay):
        ScheduleService.update_booking_rules(
            ScheduleService.get_default_for_user(self.host), requires_approval=True
        )
        booking = self._booking()

        self._post(self._manage(booking, "reschedule/"), self._new_time())

        booking.refresh_from_db()
        self.assertEqual(booking.status, "pending")
        calls = {call.args[1][0]: call.args[3] for call in mock_delay.call_args_list}
        self.assertEqual(calls["host@example.com"]["heading"], "Rescheduled booking needs your approval")
        self.assertEqual(calls["guest@example.com"]["heading"], "Reschedule request received")
        for call in mock_delay.call_args_list:
            self.assertIsNone(call.args[4])

    def test_a_repeating_booking_cannot_be_rescheduled(self, mock_delay):
        booking = self._booking(frequency="2", end_recur=date(2030, 3, 5))

        response = self._post(self._manage(booking, "reschedule/"), self._new_time())

        self.assertEqual(response.status_code, 422)

    def test_cannot_reschedule_into_the_past_or_a_cancelled_booking(self, mock_delay):
        booking = self._booking()

        past = self._post(
            self._manage(booking, "reschedule/"),
            self._new_time(start_date="2020-01-09", end_date="2020-01-09"),
        )
        self._post(self._manage(booking, "cancel/"))
        cancelled = self._post(self._manage(booking, "reschedule/"), self._new_time())

        self.assertEqual(past.status_code, 422)
        self.assertEqual(cancelled.status_code, 409)

    def test_bad_reschedule_input_is_a_validation_error(self, mock_delay):
        booking = self._booking()

        backwards = self._post(
            self._manage(booking, "reschedule/"),
            self._new_time(start_time="15:00:00", end_time="14:00:00"),
        )
        bad_zone = self._post(
            self._manage(booking, "reschedule/"), self._new_time(user_timezone="Mars/Olympus")
        )

        self.assertEqual(backwards.status_code, 422)
        self.assertEqual(bad_zone.status_code, 422)
        booking.refresh_from_db()
        self.assertEqual(booking.revision, 0)

    def test_rescheduling_uses_the_guests_timezone(self, mock_delay):
        booking = self._booking()

        self._post(
            self._manage(booking, "reschedule/"),
            self._new_time(user_timezone="America/New_York"),
        )

        booking.refresh_from_db()
        self.assertEqual(booking.timezone, "America/New_York")
        self.assertEqual(booking.start_time, time(14, 0))  # the guest's own clock time


@patch("dashboard.tasks.email_sender.delay")
class BookingCancelRescheduleSignalTests(TestCase):
    """The new signals follow the same rules as the others: sent after commit, once."""

    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        open_all_hours(ScheduleService.get_or_create_default_for_user(self.host))
        self.received = []

    def _listen(self, signal):
        def receiver(sender, booking, **kwargs):
            self.received.append((signal, booking.status, kwargs))

        signal.connect(receiver, weak=False)
        self.addCleanup(signal.disconnect, receiver)

    def _booking(self):
        return Event.objects.create(
            user=self.host,
            title="Intro call",
            type=EventTypes.PUBLIC.value,
            start_date=date(2030, 1, 8),
            start_time=time(10, 0),
            end_date=date(2030, 1, 8),
            end_time=time(10, 30),
            timezone="UTC",
            attendees="guest@example.com",
            status="confirmed",
        )

    def test_cancelling_sends_booking_cancelled_with_who_and_what_it_was(self, mock_delay):
        self._listen(booking_cancelled)
        booking = self._booking()

        with self.captureOnCommitCallbacks(execute=True):
            BookingService.cancel_booking(booking, cancelled_by="guest")

        [(signal, status, extra)] = self.received
        self.assertEqual(status, "cancelled")
        self.assertEqual(extra["cancelled_by"], "guest")
        self.assertEqual(extra["previous_status"], "confirmed")

    def test_rescheduling_sends_booking_rescheduled_after_commit(self, mock_delay):
        self._listen(booking_rescheduled)
        booking = self._booking()

        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            BookingService.reschedule_booking(
                booking,
                {
                    "start_date": date(2030, 1, 9),
                    "start_time": time(14, 0),
                    "end_date": date(2030, 1, 9),
                    "end_time": time(14, 30),
                    "user_timezone": "UTC",
                },
            )
        self.assertEqual(self.received, [])
        for callback in callbacks:
            callback()

        self.assertEqual(len(self.received), 1)


@patch("dashboard.tasks.email_sender.delay")
class ConcurrentBookingTests(TransactionTestCase):
    """Real transactions on separate connections: the host lock must make simultaneous
    requests for one slot take turns, so exactly one wins."""

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123"
        )

    def _data(self, email):
        return {
            "start_date": date(2030, 1, 8),
            "start_time": time(10, 0),
            "end_date": date(2030, 1, 8),
            "end_time": time(10, 30),
            "title": "Intro call",
            "email": email,
            "user_timezone": "UTC",
            "repeat_type": "no",
        }

    def test_simultaneous_bookings_for_one_slot_only_save_one(self, mock_delay):
        import threading
        from django.db import connection

        barrier = threading.Barrier(2)
        outcomes = []

        def attempt(email):
            try:
                barrier.wait()
                BookingService.create_booking(self.host, self._data(email))
                outcomes.append("booked")
            except BookingConflictError:
                outcomes.append("conflict")
            finally:
                connection.close()

        threads = [
            threading.Thread(target=attempt, args=(f"guest{i}@example.com",))
            for i in range(2)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(outcomes), ["booked", "conflict"])
        self.assertEqual(Event.objects.filter(user=self.host).count(), 1)


class CalendarModelAndAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="owner@example.com", password="password123")
        self.other = User.objects.create_user(email="other@example.com", password="password123")
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.team_calendar = CalendarModel.objects.create(
            name="Acme team", kind=CalendarKind.TEAM.value, workspace=self.workspace
        )
        self.personal = CalendarModel.objects.create(name="Mine", owner=self.owner)

    def join(self, user, role_name):
        role, _ = WorkspaceRole.objects.get_or_create(
            name=role_name, defaults={"label": role_name, "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=user, role=role)

    def test_personal_calendar_is_for_its_owner_only(self):
        self.assertTrue(CalendarAccessService.can_view(self.personal, self.owner))
        self.assertTrue(CalendarAccessService.can_manage(self.personal, self.owner))
        self.assertFalse(CalendarAccessService.can_view(self.personal, self.other))
        self.assertFalse(CalendarAccessService.can_manage(self.personal, self.other))

    def test_anonymous_user_gets_nothing(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(CalendarAccessService.can_view(self.team_calendar, AnonymousUser()))
        self.assertFalse(CalendarAccessService.can_manage(self.personal, AnonymousUser()))
        self.assertEqual(CalendarAccessService.visible_to(AnonymousUser()).count(), 0)

    def test_team_calendar_members_view_but_only_managers_change(self):
        self.join(self.other, WorkspaceRoleName.MEMBER.value)
        self.assertTrue(CalendarAccessService.can_view(self.team_calendar, self.other))
        self.assertFalse(CalendarAccessService.can_manage(self.team_calendar, self.other))
        self.join(self.owner, WorkspaceRoleName.MANAGER.value)
        self.assertTrue(CalendarAccessService.can_manage(self.team_calendar, self.owner))

    def test_non_member_cannot_see_team_calendar(self):
        self.assertFalse(CalendarAccessService.can_view(self.team_calendar, self.other))

    def test_visible_to_lists_own_and_workspace_calendars_once(self):
        self.join(self.owner, WorkspaceRoleName.ADMIN.value)
        self.join(self.other, WorkspaceRoleName.MEMBER.value)
        self.assertCountEqual(
            CalendarAccessService.visible_to(self.owner), [self.personal, self.team_calendar]
        )
        self.assertCountEqual(CalendarAccessService.visible_to(self.other), [self.team_calendar])

    def test_kind_must_match_owner(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CalendarModel.objects.create(name="Bad", kind=CalendarKind.TEAM.value, owner=self.owner)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CalendarModel.objects.create(name="Bad", kind=CalendarKind.PERSONAL.value)

    def test_only_one_default_calendar_per_owner(self):
        CalendarModel.objects.create(name="First", owner=self.owner, is_default=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CalendarModel.objects.create(name="Second", owner=self.owner, is_default=True)


class CalendarEndpointTests(APITestCase):
    list_url = "/api/v1/event/calendars/"

    def setUp(self):
        self.user = User.objects.create_user(email="me@example.com", password="password123")
        self.other = User.objects.create_user(email="other@example.com", password="password123")
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.client.force_authenticate(user=self.user)

    def join(self, user, role_name):
        role, _ = WorkspaceRole.objects.get_or_create(
            name=role_name, defaults={"label": role_name, "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=user, role=role)

    def detail(self, calendar):
        return f"{self.list_url}{calendar.public_id}/"

    def test_requires_login(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.list_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_first_personal_calendar_becomes_default_and_second_does_not(self):
        first = self.client.post(self.list_url, {"name": "Work", "timezone": "Africa/Lagos"})
        second = self.client.post(self.list_url, {"name": "Side"})
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertTrue(first.json()["data"]["calendar"]["is_default"])
        self.assertFalse(second.json()["data"]["calendar"]["is_default"])
        self.assertEqual(first.json()["data"]["calendar"]["timezone"], "Africa/Lagos")

    def test_creating_a_new_default_takes_the_flag_from_the_old_one(self):
        old = CalendarModel.objects.create(name="Old", owner=self.user, is_default=True)
        response = self.client.post(self.list_url, {"name": "New", "is_default": True})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        old.refresh_from_db()
        self.assertFalse(old.is_default)

    def test_invalid_input_is_422(self):
        self.assertEqual(self.client.post(self.list_url, {}).status_code, 422)
        self.assertEqual(
            self.client.post(self.list_url, {"name": "X", "timezone": "Mars/Base"}).status_code, 422
        )
        self.assertEqual(
            self.client.post(self.list_url, {"name": "X", "kind": "team"}).status_code, 422
        )
        self.assertEqual(
            self.client.post(self.list_url, {"name": "X", "workspace": "acme"}).status_code, 422
        )

    def test_list_shows_own_and_workspace_calendars_but_not_strangers(self):
        self.join(self.user, WorkspaceRoleName.MEMBER.value)
        mine = CalendarModel.objects.create(name="Mine", owner=self.user)
        team = CalendarModel.objects.create(name="Team", kind="team", workspace=self.workspace)
        CalendarModel.objects.create(name="Theirs", owner=self.other)
        data = self.client.get(self.list_url).json()["data"]["calendars"]
        self.assertCountEqual([c["id"] for c in data], [str(mine.public_id), str(team.public_id)])
        self.assertEqual({c["workspace"] for c in data}, {None, "acme"})

    def test_team_calendar_needs_a_manager_role(self):
        self.join(self.user, WorkspaceRoleName.MEMBER.value)
        body = {"name": "Team", "kind": "team", "workspace": "acme"}
        self.assertEqual(self.client.post(self.list_url, body).status_code, 404)
        WorkspaceMembership.objects.update(
            role=WorkspaceRole.objects.get_or_create(
                name=WorkspaceRoleName.MANAGER.value, defaults={"label": "m", "is_system": True}
            )[0]
        )
        response = self.client.post(self.list_url, body)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["data"]["calendar"]["workspace"], "acme")
        self.assertTrue(response.json()["data"]["calendar"]["is_default"])

    def test_unknown_workspace_looks_the_same_as_a_forbidden_one(self):
        response = self.client.post(self.list_url, {"name": "T", "kind": "team", "workspace": "nope"})
        self.assertEqual(response.status_code, 404)

    def test_stranger_cannot_even_see_a_calendar(self):
        theirs = CalendarModel.objects.create(name="Theirs", owner=self.other)
        self.assertEqual(self.client.get(self.detail(theirs)).status_code, 404)
        self.assertEqual(self.client.patch(self.detail(theirs), {"name": "x"}).status_code, 404)
        self.assertEqual(self.client.delete(self.detail(theirs)).status_code, 404)

    def test_owner_can_rename_and_change_timezone(self):
        calendar = CalendarModel.objects.create(name="Old", owner=self.user, is_default=True)
        response = self.client.patch(self.detail(calendar), {"name": "New", "timezone": "Europe/Paris"})
        self.assertEqual(response.status_code, 200)
        calendar.refresh_from_db()
        self.assertEqual((calendar.name, calendar.timezone), ("New", "Europe/Paris"))
        self.assertEqual(self.client.patch(self.detail(calendar), {"timezone": "bad"}).status_code, 422)

    def test_making_another_calendar_the_default_moves_the_flag(self):
        first = CalendarModel.objects.create(name="A", owner=self.user, is_default=True)
        second = CalendarModel.objects.create(name="B", owner=self.user)
        self.assertEqual(self.client.patch(self.detail(second), {"is_default": True}).status_code, 200)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.is_default, second.is_default), (False, True))

    def test_default_calendar_cannot_be_deleted_but_others_can(self):
        default = CalendarModel.objects.create(name="A", owner=self.user, is_default=True)
        extra = CalendarModel.objects.create(name="B", owner=self.user)
        self.assertEqual(self.client.delete(self.detail(default)).status_code, 409)
        self.assertEqual(self.client.delete(self.detail(extra)).status_code, 200)
        self.assertFalse(CalendarModel.objects.filter(pk=extra.pk).exists())
        self.assertTrue(CalendarModel.objects.filter(pk=default.pk).exists())

    def test_workspace_member_can_view_but_not_change_a_team_calendar(self):
        self.join(self.user, WorkspaceRoleName.MEMBER.value)
        team = CalendarModel.objects.create(name="Team", kind="team", workspace=self.workspace)
        self.assertEqual(self.client.get(self.detail(team)).status_code, 200)
        self.assertEqual(self.client.patch(self.detail(team), {"name": "x"}).status_code, 403)
        self.assertEqual(self.client.delete(self.detail(team)).status_code, 403)
        team.refresh_from_db()
        self.assertEqual(team.name, "Team")

    def test_settings_default_on_create_and_are_returned(self):
        calendar = self.client.post(self.list_url, {"name": "W"}).json()["data"]["calendar"]
        self.assertEqual(
            (calendar["language"], calendar["buffer_before_minutes"], calendar["buffer_after_minutes"]),
            ("en", 0, 0),
        )

    def test_settings_can_be_set_on_create_and_changed_later(self):
        body = {"name": "W", "buffer_before_minutes": 10, "buffer_after_minutes": 15}
        calendar = self.client.post(self.list_url, body).json()["data"]["calendar"]
        self.assertEqual((calendar["buffer_before_minutes"], calendar["buffer_after_minutes"]), (10, 15))
        url = f"{self.list_url}{calendar['id']}/"
        response = self.client.patch(url, {"buffer_after_minutes": 30, "language": "en"})
        self.assertEqual(response.status_code, 200)
        saved = CalendarModel.objects.get(public_id=calendar["id"])
        self.assertEqual((saved.buffer_before_minutes, saved.buffer_after_minutes), (10, 30))

    def test_bad_settings_are_422(self):
        calendar = CalendarModel.objects.create(name="W", owner=self.user)
        for bad in ({"buffer_before_minutes": -1}, {"buffer_after_minutes": 241}, {"language": "xx"}):
            self.assertEqual(self.client.patch(self.detail(calendar), bad).status_code, 422, bad)
            self.assertEqual(self.client.post(self.list_url, {"name": "X", **bad}).status_code, 422, bad)

    def test_member_cannot_change_team_calendar_settings(self):
        self.join(self.user, WorkspaceRoleName.MEMBER.value)
        team = CalendarModel.objects.create(name="Team", kind="team", workspace=self.workspace)
        self.assertEqual(self.client.patch(self.detail(team), {"buffer_after_minutes": 5}).status_code, 403)


class CalendarAccessListTests(APITestCase):
    def setUp(self):
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.admin = self.user_in("admin@example.com", WorkspaceRoleName.ADMIN.value)
        self.manager = self.user_in("manager@example.com", WorkspaceRoleName.MANAGER.value)
        self.member = self.user_in("member@example.com", WorkspaceRoleName.MEMBER.value)
        self.outsider = User.objects.create_user(email="out@example.com", password="password123")
        self.calendar = CalendarModel.objects.create(
            name="Founders", kind="team", workspace=self.workspace
        )
        self.url = f"/api/v1/event/calendars/{self.calendar.public_id}/"

    def user_in(self, email, role_name):
        user = User.objects.create_user(email=email, password="password123")
        role, _ = WorkspaceRole.objects.get_or_create(
            name=role_name, defaults={"label": role_name, "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=user, role=role)
        return user

    def restrict(self):
        self.calendar.is_restricted = True
        self.calendar.save()

    def test_open_calendar_keeps_role_rules(self):
        self.assertTrue(CalendarAccessService.can_view(self.calendar, self.member))
        self.assertFalse(CalendarAccessService.can_manage(self.calendar, self.member))
        self.assertTrue(CalendarAccessService.can_manage(self.calendar, self.manager))

    def test_listed_edit_level_lets_a_plain_member_change_the_calendar(self):
        self.calendar.members.create(user=self.member, level="edit")
        self.assertTrue(CalendarAccessService.can_manage(self.calendar, self.member))

    def test_listed_view_level_does_not_allow_changes(self):
        self.calendar.members.create(user=self.member, level="view")
        self.assertFalse(CalendarAccessService.can_manage(self.calendar, self.member))

    def test_restricted_calendar_hides_from_unlisted_members_and_managers(self):
        self.restrict()
        for user in (self.member, self.manager, self.outsider):
            self.assertFalse(CalendarAccessService.can_view(self.calendar, user))
            self.assertFalse(CalendarAccessService.can_manage(self.calendar, user))
            self.assertNotIn(self.calendar, CalendarAccessService.visible_to(user))

    def test_restricted_calendar_stays_open_to_admin_and_listed_people(self):
        self.restrict()
        self.calendar.members.create(user=self.member, level="view")
        self.assertTrue(CalendarAccessService.can_view(self.calendar, self.admin))
        self.assertTrue(CalendarAccessService.can_manage(self.calendar, self.admin))
        self.assertTrue(CalendarAccessService.can_view(self.calendar, self.member))
        for user in (self.admin, self.member):
            self.assertIn(self.calendar, CalendarAccessService.visible_to(user))

    def test_visible_to_agrees_with_can_view(self):
        self.restrict()
        self.calendar.members.create(user=self.manager, level="edit")
        for user in (self.admin, self.manager, self.member, self.outsider):
            self.assertEqual(
                CalendarAccessService.can_view(self.calendar, user),
                CalendarAccessService.visible_to(user).filter(pk=self.calendar.pk).exists(),
            )

    def test_admin_restricts_and_unrestricts_via_patch(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.patch(self.url, {"is_restricted": True}).status_code, 200)
        self.calendar.refresh_from_db()
        self.assertTrue(self.calendar.is_restricted)
        self.client.patch(self.url, {"is_restricted": False})
        self.calendar.refresh_from_db()
        self.assertFalse(self.calendar.is_restricted)

    def test_manager_and_listed_editor_cannot_restrict(self):
        self.calendar.members.create(user=self.member, level="edit")
        for user in (self.manager, self.member):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.patch(self.url, {"is_restricted": True}).status_code, 403)
        self.calendar.refresh_from_db()
        self.assertFalse(self.calendar.is_restricted)

    def test_personal_calendar_cannot_be_restricted(self):
        mine = CalendarModel.objects.create(name="Mine", owner=self.admin)
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(f"/api/v1/event/calendars/{mine.public_id}/", {"is_restricted": True})
        self.assertEqual(response.status_code, 422)

    def test_admin_manages_the_list(self):
        self.client.force_authenticate(user=self.admin)
        members_url = f"{self.url}members/"
        added = self.client.post(members_url, {"user_id": self.member.public_id, "level": "view"})
        self.assertEqual(added.status_code, 200)
        self.client.post(members_url, {"user_id": self.member.public_id, "level": "edit"})
        listed = self.client.get(members_url).json()["data"]["members"]
        self.assertEqual([(m["email"], m["level"]) for m in listed], [("member@example.com", "edit")])
        removed = self.client.delete(f"{members_url}{self.member.public_id}/")
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(self.client.delete(f"{members_url}{self.member.public_id}/").status_code, 404)

    def test_only_workspace_members_can_be_listed(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            f"{self.url}members/", {"user_id": self.outsider.public_id, "level": "view"}
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self.calendar.members.exists())

    def test_bad_level_is_422(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(f"{self.url}members/", {"user_id": self.member.public_id, "level": "boss"})
        self.assertEqual(response.status_code, 422)

    def test_manager_and_listed_editor_cannot_change_the_list(self):
        self.calendar.members.create(user=self.member, level="edit")
        body = {"user_id": self.manager.public_id, "level": "view"}
        for user in (self.manager, self.member):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.post(f"{self.url}members/", body).status_code, 403)

    def test_unlisted_person_on_a_restricted_calendar_gets_404_everywhere(self):
        self.restrict()
        self.client.force_authenticate(user=self.member)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.get(f"{self.url}members/").status_code, 404)
        self.assertEqual(
            self.client.post(f"{self.url}members/", {"user_id": self.member.public_id, "level": "edit"}).status_code,
            404,
        )


class CalendarTenancyTests(APITestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        self.other = User.objects.create_user(email="other@example.com", password="password123")

    def _booking(self, user, **overrides):
        fields = {
            "user": user,
            "title": "Call",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 7, 1),
            "start_time": time(9, 0),
            "end_date": date(2030, 7, 1),
            "end_time": time(9, 30),
            "timezone": "UTC",
            "attendees": "guest@example.com",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def test_default_calendar_is_created_once_per_user(self):
        first = CalendarModel.objects.default_for(self.host)
        second = CalendarModel.objects.default_for(self.host)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual((first.kind, first.owner, first.is_default), ("personal", self.host, True))
        self.assertNotEqual(first.pk, CalendarModel.objects.default_for(self.other).pk)

    def test_a_new_booking_lands_on_the_hosts_default_calendar(self):
        booking = self._booking(self.host)
        self.assertEqual(booking.calendar, CalendarModel.objects.default_for(self.host))
        self.assertEqual(CalendarModel.objects.filter(owner=self.host).count(), 1)

    def test_a_booking_can_be_placed_on_another_calendar(self):
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        self.assertEqual(self._booking(self.host, calendar=side).calendar, side)

    def test_a_new_schedule_belongs_to_the_default_calendar(self):
        schedule = ScheduleService.get_or_create_default_for_user(self.host)
        self.assertEqual(schedule.calendar, CalendarModel.objects.default_for(self.host))

    def test_booking_through_the_service_uses_the_default_calendar(self):
        schedule = open_all_hours(ScheduleService.get_or_create_default_for_user(self.host))
        booking = BookingService.create_booking(
            self.host,
            {
                "title": "Intro",
                "email": "guest@example.com",
                "start_date": date(2030, 7, 2),
                "start_time": time(9, 0),
                "end_date": date(2030, 7, 2),
                "end_time": time(9, 30),
                "user_timezone": "UTC",
                "repeat_type": "no",
            },
        )
        self.assertEqual(booking.calendar.owner, self.host)
        self.assertEqual(schedule.calendar, booking.calendar)

    def test_calendar_with_bookings_cannot_be_deleted(self):
        CalendarModel.objects.default_for(self.host)
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        self._booking(self.host, calendar=side)
        self.client.force_authenticate(user=self.host)
        response = self.client.delete(f"/api/v1/event/calendars/{side.public_id}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(CalendarModel.objects.filter(pk=side.pk).exists())

    def _two_calendars_with_a_booking_each(self):
        main = CalendarModel.objects.default_for(self.host)
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        self._booking(self.host, title="On main")
        self._booking(self.host, title="On side", calendar=side, start_time=time(11, 0), end_time=time(11, 30))
        self.client.force_authenticate(user=self.host)
        return main, side

    def _titles(self, response):
        self.assertEqual(response.status_code, 200, response.content)
        return sorted(b["title"] for b in response.json()["data"]["bookings"])

    def test_calendar_endpoint_filters_bookings_by_calendar(self):
        main, side = self._two_calendars_with_a_booking_each()
        window = {"start": "2030-06-30", "end": "2030-07-02"}
        self.assertEqual(self._titles(self.client.get("/api/v1/event/calendar/", window)), ["On main", "On side"])
        self.assertEqual(
            self._titles(self.client.get("/api/v1/event/calendar/", {**window, "calendar": str(side.public_id)})),
            ["On side"],
        )
        self.assertEqual(
            self._titles(self.client.get("/api/v1/event/calendar/", {**window, "calendar": str(main.public_id)})),
            ["On main"],
        )

    def test_upcoming_endpoint_filters_bookings_by_calendar(self):
        main, side = self._two_calendars_with_a_booking_each()
        Event.objects.update(start_date=date.today() + timedelta(days=3), end_date=date.today() + timedelta(days=3))
        for booking in Event.objects.all():
            booking.save()
        url = "/api/v1/event/calendar/upcoming/"
        self.assertEqual(self._titles(self.client.get(url)), ["On main", "On side"])
        self.assertEqual(self._titles(self.client.get(url, {"calendar": str(side.public_id)})), ["On side"])

    def test_calendar_filter_rejects_bad_and_unseen_calendars(self):
        self._two_calendars_with_a_booking_each()
        stranger = CalendarModel.objects.create(name="Theirs", owner=self.other)
        window = {"start": "2030-06-30", "end": "2030-07-02"}
        self.assertEqual(self.client.get("/api/v1/event/calendar/", {**window, "calendar": "nope"}).status_code, 422)
        self.assertEqual(
            self.client.get("/api/v1/event/calendar/", {**window, "calendar": str(stranger.public_id)}).status_code, 404
        )
        self.assertEqual(
            self.client.get("/api/v1/event/calendar/upcoming/", {"calendar": str(stranger.public_id)}).status_code, 404
        )

    def test_deleting_a_user_removes_their_calendars_and_bookings(self):
        self._booking(self.host)
        self.host.delete()
        self.assertEqual(Event.objects.count(), 0)
        self.assertFalse(CalendarModel.objects.filter(owner__email="host@example.com").exists())

    def test_empty_calendar_can_still_be_deleted(self):
        CalendarModel.objects.default_for(self.host)
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        self.client.force_authenticate(user=self.host)
        self.assertEqual(self.client.delete(f"/api/v1/event/calendars/{side.public_id}/").status_code, 200)


class CalendarBackfillMigrationTests(TransactionTestCase):
    """Runs the real migration over rows written the way the old schema wrote them."""

    before = [("event", "0010_bookings_and_schedules_on_calendars")]
    after = [("event", "0011_backfill_default_calendars")]

    def _migrate(self, targets):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor

        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor

        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_existing_rows_move_onto_one_default_calendar_per_user(self):
        old = self._migrate(self.before)
        OldEvent, OldSchedule = old.get_model("event", "Event"), old.get_model("event", "Schedule")
        # The real user model supplies the owners; only the event tables are rolled back
        user = User.objects.create_user(email="legacy@example.com", password="password123")
        idle = User.objects.create_user(email="idle@example.com", password="password123")
        OldSchedule.objects.create(user_id=user.pk, is_default=True, timezone="Africa/Lagos")
        for day in (1, 2):
            OldEvent.objects.create(
                user_id=user.pk,
                start_date=date(2030, 7, day),
                start_time=time(9, 0),
                end_date=date(2030, 7, day),
                end_time=time(9, 30),
                timezone="UTC",
                start_at=datetime(2030, 7, day, 9, 0, tzinfo=dt_timezone.utc),
                end_at=datetime(2030, 7, day, 9, 30, tzinfo=dt_timezone.utc),
            )

        new = self._migrate(self.after)
        Calendar = new.get_model("event", "Calendar")
        calendar = Calendar.objects.get(owner_id=user.pk)
        self.assertEqual((calendar.kind, calendar.is_default, calendar.timezone), ("personal", True, "Africa/Lagos"))
        self.assertEqual(new.get_model("event", "Event").objects.filter(calendar=calendar).count(), 2)
        self.assertEqual(new.get_model("event", "Schedule").objects.filter(calendar=calendar).count(), 1)
        self.assertFalse(Calendar.objects.filter(owner_id=idle.pk).exists())


class BookingSearchTests(APITestCase):
    url = "/api/v1/event/search/"

    def setUp(self):
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.host = self.user_in("host@example.com", WorkspaceRoleName.MEMBER.value)
        self.colleague = self.user_in("colleague@example.com", WorkspaceRoleName.MEMBER.value)
        self.outsider = User.objects.create_user(email="out@example.com", password="password123")
        self.personal = CalendarModel.objects.default_for(self.host)
        self.team = CalendarModel.objects.create(name="Sales", kind="team", workspace=self.workspace)

    def user_in(self, email, role_name):
        user = User.objects.create_user(email=email, password="password123")
        role, _ = WorkspaceRole.objects.get_or_create(
            name=role_name, defaults={"label": role_name, "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=user, role=role)
        return user

    def booking(self, user, calendar=None, day=1, **overrides):
        fields = {
            "user": user,
            "title": "Strategy call",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 7, day),
            "start_time": time(9, 0),
            "end_date": date(2030, 7, day),
            "end_time": time(9, 30),
            "timezone": "UTC",
            "attendees": "guest@example.com",
        }
        if calendar is not None:
            fields["calendar"] = calendar
        fields.update(overrides)
        return Event.objects.create(**fields)

    def search(self, user, **params):
        self.client.force_authenticate(user)
        return self.client.get(self.url, params)

    def titles(self, response):
        return [item["title"] for item in response.json()["data"]["bookings"]]

    def test_requires_sign_in(self):
        self.assertEqual(self.client.get(self.url, {"q": "call"}).status_code, 401)

    def test_finds_by_title_note_and_guest_email_ignoring_case(self):
        self.booking(self.host, title="Roadmap review", day=1)
        self.booking(self.host, title="Intro", note="Bring the BUDGET sheet", day=2)
        self.booking(self.host, title="Chat", attendees="Pat@Client.io", day=3)
        self.assertEqual(self.titles(self.search(self.host, q="roadmap")), ["Roadmap review"])
        self.assertEqual(self.titles(self.search(self.host, q="budget")), ["Intro"])
        self.assertEqual(self.titles(self.search(self.host, q="client.io")), ["Chat"])

    def test_searches_every_visible_calendar_newest_first(self):
        self.booking(self.host, self.personal, day=1, title="Call A")
        self.booking(self.colleague, self.team, day=5, title="Call B")
        response = self.search(self.host, q="call")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.titles(response), ["Call B", "Call A"])
        data = response.json()["data"]
        self.assertEqual(data["total"], 2)
        first = data["bookings"][0]
        self.assertEqual(first["host"], self.colleague.name)
        self.assertEqual(
            first["calendar"],
            {"id": str(self.team.public_id), "name": "Sales", "kind": "team", "workspace": "acme"},
        )

    def test_never_returns_bookings_from_calendars_the_user_cannot_see(self):
        self.booking(self.host, self.personal, title="Private call")
        self.assertEqual(self.titles(self.search(self.colleague, q="call")), [])
        self.assertEqual(self.titles(self.search(self.outsider, q="call")), [])
        self.assertEqual(self.search(self.host, q="call").json()["data"]["total"], 1)

    def test_restricted_team_calendar_only_shows_to_listed_people(self):
        self.team.is_restricted = True
        self.team.save()
        self.booking(self.colleague, self.team, title="Board call")
        self.assertEqual(self.titles(self.search(self.host, q="board")), [])
        self.team.members.create(user=self.host, level="view")
        self.assertEqual(self.titles(self.search(self.host, q="board")), ["Board call"])

    def test_calendar_filter_narrows_and_can_be_repeated(self):
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        self.booking(self.host, self.personal, day=1, title="Call personal")
        self.booking(self.host, side, day=2, title="Call side")
        self.booking(self.colleague, self.team, day=3, title="Call team")
        only_side = self.search(self.host, q="call", calendar=str(side.public_id))
        self.assertEqual(self.titles(only_side), ["Call side"])
        self.client.force_authenticate(self.host)
        two = self.client.get(
            f"{self.url}?q=call&calendar={side.public_id}&calendar={self.team.public_id}"
        )
        self.assertEqual(self.titles(two), ["Call team", "Call side"])

    def test_calendar_filter_errors(self):
        self.assertEqual(self.search(self.host, q="call", calendar="nope").status_code, 422)
        stranger = CalendarModel.objects.default_for(self.outsider)
        self.assertEqual(
            self.search(self.host, q="call", calendar=str(stranger.public_id)).status_code, 404
        )

    def test_status_filter_and_validation(self):
        self.booking(self.host, day=1, title="Call ok")
        self.booking(self.host, day=2, title="Call later", status=BookingStatus.PENDING.value)
        self.assertEqual(self.titles(self.search(self.host, q="call", status="pending")), ["Call later"])
        self.assertEqual(self.search(self.host, q="call", status="bogus").status_code, 422)

    def test_query_and_paging_are_validated(self):
        for params in (
            {},
            {"q": "a"},
            {"q": "x" * 101},
            {"q": "call", "limit": 0},
            {"q": "call", "limit": 51},
            {"q": "call", "limit": "ten"},
            {"q": "call", "offset": -1},
        ):
            self.assertEqual(self.search(self.host, **params).status_code, 422, params)

    def test_paging(self):
        for day in range(1, 6):
            self.booking(self.host, day=day, title=f"Call {day}")
        first = self.search(self.host, q="call", limit=2).json()["data"]
        second = self.search(self.host, q="call", limit=2, offset=2).json()["data"]
        self.assertEqual(first["total"], 5)
        self.assertEqual([b["title"] for b in first["bookings"]], ["Call 5", "Call 4"])
        self.assertEqual([b["title"] for b in second["bookings"]], ["Call 3", "Call 2"])

    def test_percent_and_underscore_are_matched_literally(self):
        self.booking(self.host, day=1, title="100% done")
        self.booking(self.host, day=2, title="Plain")
        self.assertEqual(self.titles(self.search(self.host, q="100%")), ["100% done"])
        self.assertEqual(self.titles(self.search(self.host, q="__")), [])


def utc(day, hour, minute=0):
    return datetime(2030, 7, day, hour, minute, tzinfo=dt_timezone.utc)


class TeamAvailabilityIntervalTests(TestCase):
    """The interval arithmetic on its own, with plain numbers standing in for times."""

    def test_merge_sorts_joins_and_drops_empty_intervals(self):
        merged = TeamAvailabilityService.merge([(5, 8), (1, 3), (3, 4), (7, 9), (6, 6)])
        self.assertEqual(merged, [(1, 4), (5, 9)])

    def test_intersect_keeps_only_shared_time(self):
        self.assertEqual(
            TeamAvailabilityService.intersect([(0, 5), (8, 12)], [(3, 9), (11, 20)]),
            [(3, 5), (8, 9), (11, 12)],
        )
        self.assertEqual(TeamAvailabilityService.intersect([(0, 2)], [(2, 4)]), [])

    def test_subtract_cuts_busy_time_out(self):
        self.assertEqual(
            TeamAvailabilityService.subtract([(0, 10)], [(2, 3), (5, 12)]),
            [(0, 2), (3, 5)],
        )
        self.assertEqual(TeamAvailabilityService.subtract([(2, 4)], [(0, 10)]), [])
        self.assertEqual(TeamAvailabilityService.subtract([(0, 4)], []), [(0, 4)])


class TeamAvailabilityTests(APITestCase):
    """2030-07-01 is a Monday (day_of_week 1)."""

    def setUp(self):
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.ann = self.user_in("ann@example.com", WorkspaceRoleName.MEMBER.value, "Ann")
        self.bob = self.user_in("bob@example.com", WorkspaceRoleName.MEMBER.value, "Bob")
        self.admin = self.user_in("admin@example.com", WorkspaceRoleName.ADMIN.value, "Admin")
        self.outsider = User.objects.create_user(email="out@example.com", password="password123")
        self.team = CalendarModel.objects.create(name="Sales", kind="team", workspace=self.workspace)
        self.url = f"/api/v1/event/calendars/{self.team.public_id}/team-availability/"
        self.work(self.ann, 9, 17)
        self.work(self.bob, 10, 18)
        self.work(self.admin, 9, 18)

    def user_in(self, email, role_name, name):
        user = User.objects.create_user(email=email, password="password123", name=name)
        role, _ = WorkspaceRole.objects.get_or_create(
            name=role_name, defaults={"label": role_name, "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=user, role=role)
        return user

    def work(self, user, start_hour, end_hour):
        schedule = ScheduleService.get_or_create_default_for_user(user)
        ScheduleWeeklyHours.objects.create(
            schedule=schedule, day_of_week=1, start_time=time(start_hour), end_time=time(end_hour)
        )

    def book(self, user, start_hour, end_hour, **overrides):
        fields = {
            "user": user,
            "title": "Secret client meeting",
            "type": EventTypes.PUBLIC.value,
            "start_date": date(2030, 7, 1),
            "start_time": time(start_hour),
            "end_date": date(2030, 7, 1),
            "end_time": time(end_hour),
            "timezone": "UTC",
            "attendees": "client@example.com",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def get(self, user, url=None, **params):
        self.client.force_authenticate(user)
        params = {"start": "2030-07-01", "end": "2030-07-01", **params}
        return self.client.get(url or self.url, params)

    def monday_free(self, response):
        """Free windows on the Monday only (the response includes a day either side)."""
        return [
            (window["start"][11:16], window["end"][11:16])
            for window in response.json()["data"]["all_free"]
            if window["start"].startswith("2030-07-01")
        ]

    def test_everyone_free_where_all_working_hours_overlap(self):
        response = self.get(self.ann)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.monday_free(response), [("10:00", "17:00")])

    def test_bookings_cut_the_shared_windows_for_everyone(self):
        self.book(self.ann, 11, 12)
        self.book(self.bob, 14, 15)
        self.assertEqual(
            self.monday_free(self.get(self.admin)),
            [("10:00", "11:00"), ("12:00", "14:00"), ("15:00", "17:00")],
        )

    def test_each_member_is_listed_with_busy_time_and_working_hours(self):
        self.book(self.ann, 11, 12)
        members = {m["name"]: m for m in self.get(self.bob).json()["data"]["members"]}
        self.assertEqual(set(members), {"Ann", "Bob", "Admin"})
        self.assertEqual(len(members["Ann"]["busy"]), 1)
        self.assertEqual(members["Ann"]["busy"][0]["start"][11:16], "11:00")
        self.assertEqual(members["Bob"]["busy"], [])
        self.assertEqual(members["Bob"]["working_hours"][0]["start"][11:16], "10:00")

    def test_busy_time_reveals_no_titles_or_guests(self):
        self.book(self.ann, 11, 12)
        body = self.get(self.bob).content.decode()
        self.assertNotIn("Secret client meeting", body)
        self.assertNotIn("client@example.com", body)

    def test_only_confirmed_bookings_count_as_busy(self):
        self.book(self.ann, 11, 12, status=BookingStatus.PENDING.value)
        self.book(self.ann, 13, 14, status=BookingStatus.CANCELLED.value)
        self.assertEqual(self.monday_free(self.get(self.ann)), [("10:00", "17:00")])

    def test_a_member_without_a_schedule_leaves_no_shared_time(self):
        newcomer = self.user_in("new@example.com", WorkspaceRoleName.MEMBER.value, "New")
        data = self.get(self.ann).json()["data"]
        self.assertEqual(data["all_free"], [])
        self.assertEqual(
            {m["name"]: m["working_hours"] for m in data["members"]}["New"], []
        )

    def test_restricted_calendar_only_combines_the_people_with_access(self):
        self.team.is_restricted = True
        self.team.save()
        self.team.members.create(user=self.ann, level="view")
        names = {m["name"] for m in self.get(self.ann).json()["data"]["members"]}
        self.assertEqual(names, {"Ann", "Admin"})  # Bob is neither listed nor an admin
        self.assertEqual(self.monday_free(self.get(self.ann)), [("09:00", "17:00")])

    def test_people_without_access_get_404(self):
        self.assertEqual(self.get(self.outsider).status_code, 404)
        self.team.is_restricted = True
        self.team.save()
        self.assertEqual(self.get(self.bob).status_code, 404)

    def test_requires_sign_in(self):
        self.assertEqual(self.client.get(self.url, {"start": "2030-07-01", "end": "2030-07-01"}).status_code, 401)

    def test_personal_calendar_is_422(self):
        personal = CalendarModel.objects.default_for(self.ann)
        url = f"/api/v1/event/calendars/{personal.public_id}/team-availability/"
        self.assertEqual(self.get(self.ann, url).status_code, 422)

    def test_dates_are_validated(self):
        self.assertEqual(self.get(self.ann, start="soon").status_code, 422)
        self.assertEqual(self.get(self.ann, start="2030-07-05", end="2030-07-01").status_code, 422)
        self.assertEqual(self.get(self.ann, start="2030-01-01", end="2032-01-01").status_code, 422)


class CalendarDelegationTests(APITestCase):
    """A personal calendar lent to an assistant."""

    def setUp(self):
        self.boss = User.objects.create_user(email="boss@example.com", password="password123", name="Boss")
        self.assistant = User.objects.create_user(email="pa@example.com", password="password123", name="Assistant")
        self.stranger = User.objects.create_user(email="stranger@example.com", password="password123")
        self.calendar = CalendarModel.objects.default_for(self.boss)
        self.url = f"/api/v1/event/calendars/{self.calendar.public_id}/"
        self.booking = Event.objects.create(
            user=self.boss,
            title="Board prep",
            type=EventTypes.PUBLIC.value,
            start_date=date(2030, 7, 1),
            start_time=time(9, 0),
            end_date=date(2030, 7, 1),
            end_time=time(10, 0),
            timezone="UTC",
            attendees="cfo@example.com",
        )

    def delegate(self, level="view", user=None):
        self.client.force_authenticate(self.boss)
        return self.client.post(
            f"{self.url}members/", {"user_id": (user or self.assistant).public_id, "level": level}
        )

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def test_owner_lends_the_calendar_and_takes_it_back(self):
        self.assertEqual(self.delegate("edit").status_code, 200)
        self.assertTrue(CalendarAccessService.can_view(self.calendar, self.assistant))
        listed = self.client.get(f"{self.url}members/").json()["data"]["members"]
        self.assertEqual([m["level"] for m in listed], ["edit"])
        response = self.client.delete(f"{self.url}members/{self.assistant.public_id}/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CalendarAccessService.can_view(self.calendar, self.assistant))

    def test_without_delegation_the_calendar_is_invisible(self):
        client = self.as_user(self.assistant)
        self.assertEqual(client.get(self.url).status_code, 404)
        self.assertNotIn(self.calendar, CalendarAccessService.visible_to(self.assistant))

    def test_a_viewer_sees_the_calendar_and_its_bookings_but_changes_nothing(self):
        self.delegate("view")
        client = self.as_user(self.assistant)
        detail = client.get(self.url).json()["data"]["calendar"]
        self.assertEqual(detail["owner"], {"id": self.boss.public_id, "name": "Boss"})
        self.assertEqual(client.patch(self.url, {"name": "Mine now"}).status_code, 403)
        self.assertEqual(client.delete(self.url).status_code, 403)
        self.assertIn(self.calendar, CalendarAccessService.visible_to(self.assistant))

        window = {"start": "2030-07-01", "end": "2030-07-01", "calendar": str(self.calendar.public_id)}
        shown = client.get("/api/v1/event/calendar/", window).json()["data"]["bookings"]
        self.assertEqual([b["title"] for b in shown], ["Board prep"])
        found = client.get("/api/v1/event/search/", {"q": "board"}).json()["data"]
        self.assertEqual(found["total"], 1)

    def test_without_the_calendar_filter_the_assistant_sees_only_their_own_bookings(self):
        self.delegate("view")
        client = self.as_user(self.assistant)
        shown = client.get("/api/v1/event/calendar/", {"start": "2030-07-01", "end": "2030-07-01"})
        self.assertEqual(shown.json()["data"]["bookings"], [])

    def test_an_editor_changes_settings_but_not_default_delete_or_access(self):
        self.delegate("edit")
        client = self.as_user(self.assistant)
        self.assertEqual(client.patch(self.url, {"timezone": "Europe/Paris"}).status_code, 200)
        self.calendar.refresh_from_db()
        self.assertEqual(self.calendar.timezone, "Europe/Paris")
        self.assertEqual(client.patch(self.url, {"is_default": False}).status_code, 200)  # not a change
        self.assertEqual(client.patch(self.url, {"is_default": True}).status_code, 403)
        self.assertEqual(client.delete(self.url).status_code, 403)
        body = {"user_id": self.stranger.public_id, "level": "view"}
        self.assertEqual(client.post(f"{self.url}members/", body).status_code, 403)
        self.assertEqual(
            client.delete(f"{self.url}members/{self.assistant.public_id}/").status_code, 403
        )

    def test_an_editor_cannot_delete_a_non_default_calendar_either(self):
        side = CalendarModel.objects.create(name="Side", owner=self.boss)
        self.client.force_authenticate(self.boss)
        self.client.post(
            f"/api/v1/event/calendars/{side.public_id}/members/",
            {"user_id": self.assistant.public_id, "level": "edit"},
        )
        client = self.as_user(self.assistant)
        self.assertEqual(client.delete(f"/api/v1/event/calendars/{side.public_id}/").status_code, 403)
        self.assertTrue(CalendarModel.objects.filter(pk=side.pk).exists())
        self.assertEqual(self.as_user(self.boss).delete(f"/api/v1/event/calendars/{side.public_id}/").status_code, 200)

    def test_cannot_delegate_to_the_owner_or_an_unknown_person(self):
        self.client.force_authenticate(self.boss)
        own = self.client.post(f"{self.url}members/", {"user_id": self.boss.public_id, "level": "view"})
        self.assertEqual(own.status_code, 422)
        unknown = self.client.post(f"{self.url}members/", {"user_id": "nobody", "level": "view"})
        self.assertEqual(unknown.status_code, 404)

    def test_a_stranger_cannot_manage_delegation(self):
        client = self.as_user(self.stranger)
        body = {"user_id": self.stranger.public_id, "level": "edit"}
        self.assertEqual(client.post(f"{self.url}members/", body).status_code, 404)

    def test_delegation_can_change_level_and_leaves_no_audit_entry(self):
        from workspace.models import AuditLog

        self.delegate("view")
        self.delegate("edit")
        self.assertEqual(self.calendar.members.get(user=self.assistant).level, "edit")
        self.assertEqual(AuditLog.objects.count(), 0)

    def test_a_personal_calendar_still_cannot_be_restricted(self):
        self.client.force_authenticate(self.boss)
        self.assertEqual(self.client.patch(self.url, {"is_restricted": True}).status_code, 422)

    def test_team_availability_stays_team_only_for_a_delegate(self):
        self.delegate("view")
        client = self.as_user(self.assistant)
        response = client.get(
            f"{self.url}team-availability/", {"start": "2030-07-01", "end": "2030-07-01"}
        )
        self.assertEqual(response.status_code, 422)


class CalendarBookingLinkTests(APITestCase):
    """One booking link per personal calendar, each with its own hours and buffers."""

    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123", name="Host")
        self.main = CalendarModel.objects.default_for(self.host)
        self.coaching = CalendarModel.objects.create(name="Coaching", owner=self.host)
        self.monday = _next_occurrence(MONDAY)
        # Main calendar: 09:00-10:00. Coaching: 14:00-16:00
        self.main_schedule = self.hours(ScheduleService.get_or_create_default_for_user(self.host), 9, 10)
        self.coaching_schedule = self.hours(
            ScheduleService.get_or_create_for_calendar(self.coaching), 14, 16
        )
        self.slots_url = f"/api/v1/event/{self.host.public_id}/slots/"
        self.book_url = f"/api/v1/event/{self.host.public_id}/book/"

    def hours(self, schedule, start_hour, end_hour):
        ScheduleWeeklyHours.objects.create(
            schedule=schedule, day_of_week=MONDAY, start_time=time(start_hour), end_time=time(end_hour)
        )
        return schedule

    def slot_starts(self, calendar=None, **extra):
        params = {"start": str(self.monday), "end": str(self.monday), "duration": 30, **extra}
        if calendar is not None:
            params["calendar"] = str(calendar.public_id)
        response = self.client.get(self.slots_url, params)
        self.assertEqual(response.status_code, 200, response.content)
        return sorted(slot["start"][11:16] for slot in response.json()["data"]["slots"])

    def book(self, calendar, hour, minute=0, **overrides):
        payload = {
            "start_date": str(self.monday),
            "start_time": f"{hour:02d}:{minute:02d}:00",
            "end_date": str(self.monday),
            "end_time": f"{hour:02d}:{minute + 30:02d}:00",
            "email": "guest@example.com",
            "user_timezone": "UTC",
            "repeat_type": "no",
        }
        if calendar is not None:
            payload["calendar"] = str(calendar.public_id)
        payload.update(overrides)
        return self.client.post(self.book_url, data=json.dumps(payload), content_type="application/json")

    def test_each_link_offers_its_own_calendars_hours(self):
        self.assertEqual(self.slot_starts(), ["09:00", "09:30"])  # the old link, unchanged
        self.assertEqual(self.slot_starts(self.main), ["09:00", "09:30"])
        self.assertEqual(self.slot_starts(self.coaching), ["14:00", "14:30", "15:00", "15:30"])

    def test_a_calendar_with_no_hours_has_no_slots(self):
        empty = CalendarModel.objects.create(name="Empty", owner=self.host)
        self.assertEqual(self.slot_starts(empty), [])

    def test_links_to_calendars_that_arent_the_hosts_personal_ones_are_404(self):
        other = User.objects.create_user(email="other@example.com", password="password123")
        stranger = CalendarModel.objects.default_for(other)
        workspace = Workspace.objects.create(name="Acme", slug="acme")
        team = CalendarModel.objects.create(name="Sales", kind="team", workspace=workspace)
        for raw in (str(stranger.public_id), str(team.public_id), "nope"):
            response = self.client.get(
                self.slots_url, {"start": str(self.monday), "end": str(self.monday), "calendar": raw}
            )
            self.assertEqual(response.status_code, 404, raw)
            booked = self.client.post(
                self.book_url,
                data=json.dumps(
                    {
                        "start_date": str(self.monday),
                        "start_time": "09:00:00",
                        "end_date": str(self.monday),
                        "end_time": "09:30:00",
                        "email": "guest@example.com",
                        "user_timezone": "UTC",
                        "repeat_type": "no",
                        "calendar": raw,
                    }
                ),
                content_type="application/json",
            )
            self.assertEqual(booked.status_code, 404, raw)

    def test_the_public_profile_names_the_calendar_of_the_link(self):
        url = f"/api/v1/event/{self.host.public_id}/public-profile/"
        data = self.client.get(url, {"calendar": str(self.coaching.public_id)}).json()["data"]
        self.assertEqual(data["calendar"]["name"], "Coaching")
        self.assertNotIn("calendar", self.client.get(url).json()["data"])
        self.assertEqual(self.client.get(url, {"calendar": "nope"}).status_code, 404)

    def test_booking_through_a_link_lands_on_that_calendar(self):
        response = self.book(self.coaching, 14)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Event.objects.get().calendar, self.coaching)

    def test_booking_without_a_link_still_uses_the_default_calendar(self):
        self.assertEqual(self.book(None, 9).status_code, 201)
        self.assertEqual(Event.objects.get().calendar, self.main)

    def test_a_link_only_accepts_its_own_calendars_hours(self):
        # 09:00 is inside the main calendar's hours, but not Coaching's
        self.assertEqual(self.book(self.coaching, 9).status_code, 422)
        self.assertEqual(self.book(self.main, 14).status_code, 422)
        self.assertEqual(Event.objects.count(), 0)

    def test_a_link_to_a_calendar_without_hours_cannot_be_booked(self):
        empty = CalendarModel.objects.create(name="Empty", owner=self.host)
        self.assertEqual(self.book(empty, 9).status_code, 422)

    def test_the_host_cannot_be_double_booked_across_calendars(self):
        self.hours(ScheduleService.get_or_create_for_calendar(self.coaching), 9, 10)
        self.assertEqual(self.book(self.main, 9).status_code, 201)
        self.assertEqual(self.book(self.coaching, 9).status_code, 422)
        self.assertEqual(self.slot_starts(self.coaching), ["09:30", "14:00", "14:30", "15:00", "15:30"])

    def test_calendar_buffers_widen_the_gap_around_bookings(self):
        self.coaching.buffer_before_minutes = 30
        self.coaching.buffer_after_minutes = 30
        self.coaching.save()
        self.assertEqual(self.book(self.coaching, 15).status_code, 201)
        # 14:30 and 15:30 would touch the 15:00 booking; with a 30 minute buffer they are out
        self.assertEqual(self.slot_starts(self.coaching), ["14:00"])
        self.assertEqual(self.book(self.coaching, 14, 30).status_code, 422)

    def test_the_larger_of_calendar_and_schedule_buffer_applies(self):
        ScheduleService.update_booking_rules(self.coaching_schedule, buffer_after_minutes=30)
        self.coaching.buffer_after_minutes = 0
        self.coaching.save()
        # A slot occupies its own time plus the buffer after it: with a booking at 15:00,
        # the 14:30 slot would run into it, 14:00 just fits, and 15:30 is free again
        self.assertEqual(self.book(self.coaching, 15).status_code, 201)
        self.assertEqual(self.slot_starts(self.coaching), ["14:00", "15:30"])

    def test_rescheduling_is_judged_by_the_bookings_own_calendar(self):
        booking = Event.objects.get(pk=self.book(self.coaching, 14).json()["data"]["booking"]["id"])
        data = {
            "start_date": self.monday,
            "start_time": time(9, 0),
            "end_date": self.monday,
            "end_time": time(9, 30),
            "user_timezone": "UTC",
        }
        with self.assertRaises(BookingOutsideHoursError):  # 09:00 is only the main calendar's hour
            BookingService.reschedule_booking(booking, data)
        data.update(start_time=time(15, 0), end_time=time(15, 30))
        self.assertEqual(BookingService.reschedule_booking(booking, data).start_time, time(15, 0))

    def test_dashboard_hours_follow_the_selected_calendar(self):
        self.client.force_authenticate(self.host)
        params = {"start": str(self.monday), "end": str(self.monday)}

        def window_hours(**extra):
            data = self.client.get("/api/v1/event/calendar/", {**params, **extra}).json()["data"]
            return sorted({w["start"][11:16] for w in data["working_hours"] if w["start"].startswith(str(self.monday))})

        self.assertEqual(window_hours(), ["09:00"])
        self.assertEqual(window_hours(calendar=str(self.coaching.public_id)), ["14:00"])

    def test_schedule_endpoints_work_per_calendar(self):
        self.client.force_authenticate(self.host)
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        url = f"/api/v1/event/schedule/?calendar={side.public_id}"
        self.assertEqual(self.client.get(url).status_code, 404)  # no hours yet

        body = {"weekly_hours": [{"day_of_week": MONDAY, "start_time": "11:00:00", "end_time": "12:00:00"}]}
        patched = self.client.patch(url, data=json.dumps(body), content_type="application/json")
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertEqual(ScheduleService.get_for_calendar(side).timezone, side.timezone)
        self.assertEqual(self.slot_starts(side), ["11:00", "11:30"])
        # The default schedule was not touched
        self.assertEqual(self.slot_starts(), ["09:00", "09:30"])

        override = self.client.post(
            f"/api/v1/event/schedule/overrides/?calendar={side.public_id}",
            data=json.dumps({"date": str(self.monday), "is_unavailable": True}),
            content_type="application/json",
        )
        self.assertEqual(override.status_code, 201, override.content)
        self.assertEqual(self.slot_starts(side), [])
        self.assertEqual(self.slot_starts(), ["09:00", "09:30"])
        removed = self.client.delete(f"/api/v1/event/schedule/overrides/{self.monday}/?calendar={side.public_id}")
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(self.slot_starts(side), ["11:00", "11:30"])

    def test_schedule_per_calendar_access_rules(self):
        side = CalendarModel.objects.create(name="Side", owner=self.host)
        assistant = User.objects.create_user(email="pa@example.com", password="password123")
        stranger = User.objects.create_user(email="stranger@example.com", password="password123")
        workspace = Workspace.objects.create(name="Acme", slug="acme")
        team = CalendarModel.objects.create(name="Sales", kind="team", workspace=workspace)
        url = "/api/v1/event/schedule/?calendar={}"

        self.client.force_authenticate(stranger)
        self.assertEqual(self.client.get(url.format(side.public_id)).status_code, 404)
        self.client.force_authenticate(self.host)
        self.assertEqual(self.client.get(url.format(team.public_id)).status_code, 404)  # host can't see it
        self.assertEqual(self.client.get(url.format("nope")).status_code, 422)

        side.members.create(user=assistant, level="view")
        self.client.force_authenticate(assistant)
        body = json.dumps({"name": "Mine"})
        self.assertEqual(self.client.patch(url.format(side.public_id), data=body, content_type="application/json").status_code, 403)
        side.members.filter(user=assistant).update(level="edit")
        self.assertEqual(self.client.patch(url.format(side.public_id), data=body, content_type="application/json").status_code, 200)
        self.assertEqual(ScheduleService.get_for_calendar(side).user, self.host)  # the hours stay the owner's

        admin = User.objects.create_user(email="admin@example.com", password="password123")
        role, _ = WorkspaceRole.objects.get_or_create(name=WorkspaceRoleName.ADMIN.value, defaults={"label": "Admin", "is_system": True})
        WorkspaceMembership.objects.create(workspace=workspace, user=admin, role=role)
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.get(url.format(team.public_id)).status_code, 422)  # team calendars have no link

    def test_the_owner_gets_a_booking_link_and_nobody_else(self):
        assistant = User.objects.create_user(email="pa@example.com", password="password123")
        self.coaching.members.create(user=assistant, level="edit")
        expected = f"https://app.example.com/meet/{self.host.public_id}?calendar={self.coaching.public_id}"
        with self.settings(FRONTEND_BASE_URL="https://app.example.com/"):
            self.client.force_authenticate(self.host)
            listed = self.client.get("/api/v1/event/calendars/").json()["data"]["calendars"]
            self.assertIn(expected, [c["booking_url"] for c in listed])
            self.client.force_authenticate(assistant)
            seen = self.client.get(f"/api/v1/event/calendars/{self.coaching.public_id}/").json()["data"]["calendar"]
            self.assertIsNone(seen["booking_url"])


class CalendarLimitTests(APITestCase):
    url = "/api/v1/event/calendars/"

    def setUp(self):
        self.user = User.objects.create_user(email="u@example.com", password="password123")
        self.other = User.objects.create_user(email="o@example.com", password="password123")
        self.client.force_authenticate(self.user)

    def create(self, name):
        return self.client.post(self.url, {"name": name})

    def test_a_person_can_have_two_personal_calendars_and_no_more(self):
        self.assertEqual(self.create("Work").status_code, 201)
        self.assertEqual(self.create("Coaching").status_code, 201)
        third = self.create("One too many")
        self.assertEqual(third.status_code, 400)
        self.assertIn("up to 2 personal calendars", third.json()["message"])
        self.assertEqual(CalendarModel.objects.filter(owner=self.user).count(), 2)

    def test_the_automatic_default_calendar_counts(self):
        CalendarModel.objects.default_for(self.user)
        self.assertEqual(self.create("Second").status_code, 201)
        self.assertEqual(self.create("Third").status_code, 400)

    def test_deleting_a_calendar_frees_a_place(self):
        self.create("Work")
        extra = self.create("Coaching").json()["data"]["calendar"]
        self.assertEqual(self.create("Third").status_code, 400)
        self.assertEqual(self.client.delete(f"{self.url}{extra['id']}/").status_code, 200)
        self.assertEqual(self.create("Third").status_code, 201)

    def test_other_people_have_their_own_allowance(self):
        self.create("Work")
        self.create("Coaching")
        self.client.force_authenticate(self.other)
        self.assertEqual(self.create("Mine").status_code, 201)

    def test_team_calendars_are_not_counted(self):
        workspace = Workspace.objects.create(name="Acme", slug="acme")
        role, _ = WorkspaceRole.objects.get_or_create(
            name=WorkspaceRoleName.OWNER.value, defaults={"label": "Owner", "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=workspace, user=self.user, role=role)
        self.create("Work")
        self.create("Coaching")
        for name in ("Sales", "Support", "Ops"):
            response = self.client.post(self.url, {"name": name, "kind": "team", "workspace": "acme"})
            self.assertEqual(response.status_code, 201, response.content)

    def test_someone_already_over_the_limit_keeps_their_calendars(self):
        for name in ("A", "B", "C"):
            CalendarModel.objects.create(name=name, owner=self.user)
        listed = self.client.get(self.url).json()["data"]["calendars"]
        self.assertEqual(len(listed), 3)
        self.assertEqual(self.create("D").status_code, 400)

    def test_the_list_tells_the_screen_what_the_limit_is(self):
        self.assertEqual(self.client.get(self.url).json()["data"]["personal_calendar_limit"], 2)

    def test_a_paid_plan_only_needs_to_change_one_method(self):
        with patch.object(CalendarManagementService, "max_personal_calendars", return_value=5):
            for index in range(5):
                self.assertEqual(self.create(f"Calendar {index}").status_code, 201)
            self.assertEqual(self.create("Sixth").status_code, 400)


class CalendarsPageApiTests(APITestCase):
    """What the Calendars page relies on: sharing by email, and what each person may do."""

    def setUp(self):
        self.boss = User.objects.create_user(email="boss@example.com", password="password123", name="Boss")
        self.assistant = User.objects.create_user(email="Pa@Example.com", password="password123", name="Assistant")
        self.calendar = CalendarModel.objects.default_for(self.boss)
        self.url = f"/api/v1/event/calendars/{self.calendar.public_id}/"

    def test_share_by_email_ignoring_case(self):
        self.client.force_authenticate(self.boss)
        response = self.client.post(f"{self.url}members/", {"email": "pa@example.com", "level": "view"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.calendar.members.get().user, self.assistant)

    def test_share_by_unknown_email_is_404_and_needs_some_identifier(self):
        self.client.force_authenticate(self.boss)
        self.assertEqual(self.client.post(f"{self.url}members/", {"email": "nobody@example.com", "level": "view"}).status_code, 404)
        self.assertEqual(self.client.post(f"{self.url}members/", {"level": "view"}).status_code, 422)

    def test_each_calendar_says_what_the_requester_may_do(self):
        def flags(user):
            self.client.force_authenticate(user)
            c = self.client.get(self.url).json()["data"]["calendar"]
            return (c["can_manage"], c["can_administer"], c["can_manage_access"])

        self.assertEqual(flags(self.boss), (True, True, True))
        self.calendar.members.create(user=self.assistant, level="view")
        self.assertEqual(flags(self.assistant), (False, False, False))
        self.calendar.members.filter(user=self.assistant).update(level="edit")
        self.assertEqual(flags(self.assistant), (True, False, False))


class TeamBlockTests(APITestCase):
    """An admin blocks a time on a team calendar: it applies to everyone who can see the
    calendar, on their own booking links and calendars."""

    def setUp(self):
        self.workspace = Workspace.objects.create(name="Acme", slug="acme")
        self.ann = self.user_in("ann@example.com", WorkspaceRoleName.MEMBER.value, "Ann")
        self.bob = self.user_in("bob@example.com", WorkspaceRoleName.MEMBER.value, "Bob")
        self.admin = self.user_in("admin@example.com", WorkspaceRoleName.ADMIN.value, "Admin")
        self.outsider = User.objects.create_user(
            email="out@example.com", password="password123", name="Out"
        )
        self.team = CalendarModel.objects.create(name="Sales", kind="team", workspace=self.workspace)
        self.monday = _next_occurrence(MONDAY)
        self.blocks_url = f"/api/v1/event/calendars/{self.team.public_id}/blocks/"
        for person in (self.ann, self.bob, self.outsider):
            schedule = ScheduleService.get_or_create_default_for_user(person)
            ScheduleWeeklyHours.objects.create(
                schedule=schedule, day_of_week=MONDAY, start_time=time(9), end_time=time(11)
            )

    def user_in(self, email, role_name, name):
        user = User.objects.create_user(email=email, password="password123", name=name)
        role, _ = WorkspaceRole.objects.get_or_create(
            name=role_name, defaults={"label": role_name, "is_system": True}
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=user, role=role)
        return user

    def at(self, hour, minute=0):
        return datetime.combine(self.monday, time(hour, minute), tzinfo=dt_timezone.utc)

    def block(self, hour_from=9, hour_to=10, title="Team offsite", user=None, url=None, **extra):
        self.client.force_authenticate(user or self.admin)
        payload = {
            "title": title,
            "start": self.at(hour_from).isoformat(),
            "end": self.at(hour_to).isoformat(),
            **extra,
        }
        return self.client.post(url or self.blocks_url, payload, format="json")

    def slots(self, host):
        self.client.force_authenticate(None)
        response = self.client.get(
            f"/api/v1/event/{host.public_id}/slots/",
            {"start": str(self.monday), "end": str(self.monday), "duration": 30},
        )
        self.assertEqual(response.status_code, 200, response.content)
        return sorted(slot["start"][11:16] for slot in response.json()["data"]["slots"])

    def book(self, host, hour, minute=0):
        self.client.force_authenticate(None)
        return self.client.post(
            f"/api/v1/event/{host.public_id}/book/",
            data=json.dumps(
                {
                    "start_date": str(self.monday),
                    "start_time": f"{hour:02d}:{minute:02d}:00",
                    "end_date": str(self.monday),
                    "end_time": f"{hour:02d}:{minute + 30:02d}:00",
                    "email": "guest@example.com",
                    "user_timezone": "UTC",
                    "repeat_type": "no",
                }
            ),
            content_type="application/json",
        )

    # -- who may block ------------------------------------------------------------------

    def test_an_admin_blocks_time_and_everyone_loses_those_slots(self):
        self.assertEqual(self.slots(self.ann), ["09:00", "09:30", "10:00", "10:30"])
        response = self.block(9, 10)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["data"]["block"]["title"], "Team offsite")
        self.assertEqual(self.slots(self.ann), ["10:00", "10:30"])
        self.assertEqual(self.slots(self.bob), ["10:00", "10:30"])

    def test_people_outside_the_team_are_not_affected(self):
        self.block(9, 10)
        self.assertEqual(self.slots(self.outsider), ["09:00", "09:30", "10:00", "10:30"])

    def test_a_restricted_calendar_only_blocks_the_people_with_access(self):
        self.team.is_restricted = True
        self.team.save()
        self.team.members.create(user=self.ann, level="view")
        self.block(9, 10)
        self.assertEqual(self.slots(self.ann), ["10:00", "10:30"])
        self.assertEqual(self.slots(self.bob), ["09:00", "09:30", "10:00", "10:30"])

    def test_members_cannot_block_time(self):
        response = self.block(user=self.ann)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.slots(self.bob), ["09:00", "09:30", "10:00", "10:30"])

    def test_people_who_cannot_see_the_calendar_get_404(self):
        self.assertEqual(self.block(user=self.outsider).status_code, 404)

    def test_requires_sign_in(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.blocks_url).status_code, 401)

    def test_personal_calendars_cannot_block_time(self):
        personal = CalendarModel.objects.default_for(self.ann)
        url = f"/api/v1/event/calendars/{personal.public_id}/blocks/"
        self.assertEqual(self.block(user=self.ann, url=url).status_code, 422)

    def test_the_block_is_checked(self):
        self.client.force_authenticate(self.admin)
        start, end = self.at(9), self.at(10)
        cases = [
            {"title": "", "start": start.isoformat(), "end": end.isoformat()},
            {"title": "x", "start": end.isoformat(), "end": start.isoformat()},
            {"title": "x", "start": start.isoformat(), "end": start.isoformat()},
            {"title": "x", "start": start.isoformat(), "end": (start + timedelta(days=40)).isoformat()},
            {"title": "x", "start": "soon", "end": end.isoformat()},
        ]
        for payload in cases:
            response = self.client.post(self.blocks_url, payload, format="json")
            self.assertEqual(response.status_code, 422, payload)
        self.assertEqual(self.team.blocks.count(), 0)

    # -- listing and lifting ------------------------------------------------------------

    def test_members_see_blocks_that_have_not_ended(self):
        self.block(9, 10, title="Upcoming")
        past = self.team.blocks.create(
            title="Old", start_at=self.at(9) - timedelta(days=30), end_at=self.at(10) - timedelta(days=30)
        )
        self.client.force_authenticate(self.bob)
        titles = [b["title"] for b in self.client.get(self.blocks_url).json()["data"]["blocks"]]
        self.assertEqual(titles, ["Upcoming"])
        self.assertNotIn(str(past.id), self.client.get(self.blocks_url).content.decode())

    def test_lifting_a_block_frees_the_slots_again(self):
        block_id = self.block(9, 10).json()["data"]["block"]["id"]
        self.client.force_authenticate(self.admin)
        url = f"{self.blocks_url}{block_id}/"
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.slots(self.ann), ["09:00", "09:30", "10:00", "10:30"])
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_members_cannot_lift_a_block(self):
        block_id = self.block(9, 10).json()["data"]["block"]["id"]
        self.client.force_authenticate(self.ann)
        self.assertEqual(self.client.delete(f"{self.blocks_url}{block_id}/").status_code, 403)
        self.assertEqual(self.team.blocks.count(), 1)

    def test_a_block_of_another_calendar_cannot_be_lifted_through_this_one(self):
        other = CalendarModel.objects.create(name="Ops", kind="team", workspace=self.workspace)
        elsewhere = other.blocks.create(title="Ops day", start_at=self.at(9), end_at=self.at(10))
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"{self.blocks_url}{elsewhere.id}/").status_code, 404)
        self.assertEqual(other.blocks.count(), 1)

    # -- booking ------------------------------------------------------------------------

    def test_a_guest_cannot_book_into_a_block(self):
        self.block(9, 10)
        response = self.book(self.ann, 9)
        self.assertEqual(response.status_code, 422, response.content)
        self.assertFalse(Event.objects.filter(user=self.ann).exists())
        self.assertEqual(self.book(self.ann, 10).status_code, 201)

    def test_a_block_holds_even_where_several_bookings_per_slot_are_allowed(self):
        ScheduleService.update_booking_rules(
            ScheduleService.get_default_for_user(self.ann), allow_multiple_per_slot=True
        )
        self.block(9, 10)
        self.assertEqual(self.slots(self.ann), ["10:00", "10:30"])
        self.assertEqual(self.book(self.ann, 9).status_code, 422)

    def test_a_buffer_next_to_a_block_keeps_the_gap(self):
        ScheduleService.update_booking_rules(
            ScheduleService.get_default_for_user(self.ann), buffer_before_minutes=30
        )
        self.block(9, 10)
        # 10:00 would start inside the half hour kept free before it
        self.assertEqual(self.slots(self.ann), ["10:30"])

    def test_bookings_made_before_the_block_are_kept_and_counted_not_named(self):
        self.assertEqual(self.book(self.ann, 9).status_code, 201)
        response = self.block(9, 10)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["data"]["affected"], [{"name": "Ann", "bookings": 1}])
        self.assertNotIn("guest@example.com", response.content.decode())
        self.assertEqual(Event.objects.filter(user=self.ann, status="confirmed").count(), 1)

    def test_no_warning_when_nothing_is_in_the_way(self):
        self.assertEqual(self.block(9, 10).json()["data"]["affected"], [])

    # -- what people see ----------------------------------------------------------------

    def test_a_block_makes_everyone_busy_on_team_availability(self):
        self.block(9, 10)
        self.client.force_authenticate(self.ann)
        data = self.client.get(
            f"/api/v1/event/calendars/{self.team.public_id}/team-availability/",
            {"start": str(self.monday), "end": str(self.monday)},
        ).json()["data"]
        members = {m["name"]: m for m in data["members"]}
        for name in ("Ann", "Bob"):
            starts = [b["start"][11:16] for b in members[name]["busy"] if b["start"].startswith(str(self.monday))]
            self.assertEqual(starts, ["09:00"])
        free = [w["start"][11:16] for w in data["all_free"] if w["start"].startswith(str(self.monday))]
        self.assertNotIn("09:00", free)

    def test_a_block_shows_on_each_persons_own_calendar(self):
        self.block(9, 10)
        for person, expected in ((self.bob, 1), (self.outsider, 0)):
            self.client.force_authenticate(person)
            blocks = self.client.get(
                "/api/v1/event/calendar/", {"start": str(self.monday), "end": str(self.monday)}
            ).json()["data"]["blocks"]
            self.assertEqual(len(blocks), expected)
        self.assertEqual(blocks, [])
        self.client.force_authenticate(self.bob)
        shown = self.client.get(
            "/api/v1/event/calendar/", {"start": str(self.monday), "end": str(self.monday)}
        ).json()["data"]["blocks"][0]
        self.assertEqual((shown["title"], shown["calendar"]), ("Team offsite", "Sales"))


class AssistantBookingActionTests(APITestCase):
    """An assistant a calendar is lent to (edit access) accepts, declines and cancels the
    owner's bookings; with view-only access they can see them but not act on them."""

    def setUp(self):
        self.boss = User.objects.create_user(email="boss@example.com", password="password123", name="Boss")
        self.editor = User.objects.create_user(email="pa@example.com", password="password123", name="PA")
        self.viewer = User.objects.create_user(email="viewer@example.com", password="password123")
        self.stranger = User.objects.create_user(email="stranger@example.com", password="password123")
        self.calendar = CalendarModel.objects.default_for(self.boss)
        self.calendar.members.create(user=self.editor, level="edit")
        self.calendar.members.create(user=self.viewer, level="view")

    def booking(self, status_value=BookingStatus.PENDING.value):
        return Event.objects.create(
            user=self.boss,
            calendar=self.calendar,
            title="Board prep",
            type=EventTypes.PUBLIC.value,
            start_date=date(2030, 7, 1),
            start_time=time(9, 0),
            end_date=date(2030, 7, 1),
            end_time=time(10, 0),
            timezone="UTC",
            attendees="cfo@example.com",
            status=status_value,
        )

    def act(self, user, booking, action):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/v1/event/bookings/{booking.id}/{action}/")

    def test_an_editor_accepts_a_pending_booking(self):
        booking = self.booking()
        self.assertEqual(self.act(self.editor, booking, "accept").status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CONFIRMED.value)

    def test_an_editor_declines_a_pending_booking(self):
        booking = self.booking()
        self.assertEqual(self.act(self.editor, booking, "decline").status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.DECLINED.value)

    def test_an_editor_cancels_a_confirmed_booking(self):
        booking = self.booking(BookingStatus.CONFIRMED.value)
        self.assertEqual(self.act(self.editor, booking, "cancel").status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.CANCELLED.value)

    def test_the_host_still_can(self):
        booking = self.booking()
        self.assertEqual(self.act(self.boss, booking, "accept").status_code, 200)

    def test_view_only_access_sees_but_cannot_act(self):
        for action in ("accept", "decline", "cancel"):
            booking = self.booking(BookingStatus.CONFIRMED.value)
            self.assertEqual(self.act(self.viewer, booking, action).status_code, 403, action)
            booking.refresh_from_db()
            self.assertEqual(booking.status, BookingStatus.CONFIRMED.value)

    def test_strangers_cannot_even_tell_the_booking_exists(self):
        booking = self.booking()
        for action in ("accept", "decline", "cancel"):
            self.assertEqual(self.act(self.stranger, booking, action).status_code, 404, action)
        booking.refresh_from_db()
        self.assertEqual(booking.status, BookingStatus.PENDING.value)

    def test_access_taken_back_means_no_more_acting(self):
        booking = self.booking()
        self.calendar.members.filter(user=self.editor).delete()
        self.assertEqual(self.act(self.editor, booking, "accept").status_code, 404)

    def test_unknown_bookings_are_404(self):
        self.client.force_authenticate(self.editor)
        response = self.client.post(f"/api/v1/event/bookings/{uuid.uuid4()}/accept/")
        self.assertEqual(response.status_code, 404)


@patch("dashboard.tasks.email_sender.delay")
class UnreachableGuestTests(TestCase):
    """METTON-755: when the mail server refuses a guest's address, the host is told."""

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person"
        )
        self.booking = Event.objects.create(
            user=self.host,
            title="Intro call",
            type=EventTypes.PUBLIC.value,
            start_date=date(2030, 7, 1),
            start_time=time(9, 0),
            end_date=date(2030, 7, 1),
            end_time=time(9, 30),
            timezone="UTC",
            attendees="sam@gmial.com",
        )

    def refuse(self, *addresses):
        refused = {a: (550, b"No such user") for a in addresses}
        return patch(
            "dashboard.tasks.EmailService.push",
            side_effect=smtplib.SMTPRecipientsRefused(refused),
        )

    def send_to_guest(self, booking_id="use-booking", to=("sam@gmial.com",)):
        from dashboard.tasks import email_sender

        booking_id = str(self.booking.id) if booking_id == "use-booking" else booking_id
        return email_sender("Confirmed", list(to), "t.html", {}, None, booking_id=booking_id)

    def test_a_refused_guest_address_is_remembered_and_the_host_is_told(self, delay):
        with self.refuse("sam@gmial.com"):
            self.send_to_guest()

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.undeliverable_emails, "sam@gmial.com")
        [call] = delay.call_args_list
        subject, recipients, template, context = call.args[:4]
        self.assertEqual(recipients, ["host@example.com"])
        self.assertIn("Couldn't reach your guest", subject)
        self.assertIn("sam@gmial.com", context["message"])
        # The notice to the host has no booking_id, so if it fails it cannot loop
        self.assertNotIn("booking_id", call.kwargs)

    def test_the_host_hears_about_an_address_only_once(self, delay):
        with self.refuse("sam@gmial.com"):
            self.send_to_guest()
            self.send_to_guest()
            self.send_to_guest(to=("SAM@gmial.com",))

        self.assertEqual(delay.call_count, 1)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.undeliverable_emails, "sam@gmial.com")

    def test_a_second_bad_address_is_added_and_reported(self, delay):
        with self.refuse("sam@gmial.com"):
            self.send_to_guest()
        with self.refuse("pat@nowhere.invalid"):
            self.send_to_guest(to=("pat@nowhere.invalid",))

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.undeliverable_emails, "sam@gmial.com,pat@nowhere.invalid")
        self.assertEqual(delay.call_count, 2)

    def test_an_email_without_a_booking_still_fails_loudly(self, delay):
        with self.refuse("host@example.com"):
            with self.assertRaises(smtplib.SMTPRecipientsRefused):
                self.send_to_guest(booking_id=None, to=("host@example.com",))
        delay.assert_not_called()

    def test_other_mail_errors_are_not_swallowed(self, delay):
        with patch("dashboard.tasks.EmailService.push", side_effect=smtplib.SMTPServerDisconnected("down")):
            with self.assertRaises(smtplib.SMTPServerDisconnected):
                self.send_to_guest()
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.undeliverable_emails, "")

    def test_a_booking_deleted_meanwhile_is_ignored(self, delay):
        gone = str(uuid.uuid4())
        with self.refuse("sam@gmial.com"):
            self.send_to_guest(booking_id=gone)
        delay.assert_not_called()

    def test_guest_emails_carry_the_booking_id_but_host_emails_do_not(self, delay):
        from event.utils import (
            send_booking_cancelled_emails,
            send_booking_confirmation_emails,
            send_booking_declined_email,
            send_booking_rescheduled_emails,
            send_booking_request_emails,
        )

        for send in (
            send_booking_confirmation_emails,
            send_booking_request_emails,
            send_booking_declined_email,
            send_booking_rescheduled_emails,
            lambda e: send_booking_cancelled_emails(e, "host"),
        ):
            delay.reset_mock()
            send(self.booking)
            for call in delay.call_args_list:
                to_host = call.args[1] == ["host@example.com"]
                self.assertEqual("booking_id" in call.kwargs, not to_host, call.args[0])
                if not to_host:
                    self.assertEqual(call.kwargs["booking_id"], str(self.booking.id))

    def test_the_host_sees_unreachable_addresses_on_the_booking_list(self, delay):
        self.booking.undeliverable_emails = "sam@gmial.com"
        self.booking.save(update_fields=["undeliverable_emails"])
        from rest_framework.test import APIClient

        client = APIClient()
        client.force_authenticate(self.host)
        response = client.get("/api/v1/event/search/", {"q": "intro"})
        [found] = response.json()["data"]["bookings"]
        self.assertEqual(found["undeliverable_emails"], ["sam@gmial.com"])


@patch("dashboard.tasks.email_sender.delay")
class BookingReminderTests(TestCase):
    """METTON-370 / 377: one reminder per upcoming booking, to the guest and to the host."""

    NOW = datetime(2030, 7, 1, 8, 0, tzinfo=dt_timezone.utc)

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person"
        )

    def booking(self, starts_in_hours, created_hours_ago=72, **overrides):
        start = self.NOW + timedelta(hours=starts_in_hours)
        fields = {
            "user": self.host,
            "title": "Intro call",
            "type": EventTypes.PUBLIC.value,
            "start_date": start.date(),
            "start_time": start.time(),
            "end_date": (start + timedelta(minutes=30)).date(),
            "end_time": (start + timedelta(minutes=30)).time(),
            "timezone": "UTC",
            "attendees": "guest@example.com",
        }
        fields.update(overrides)
        event = Event.objects.create(**fields)
        Event.objects.filter(pk=event.pk).update(
            created_at=self.NOW - timedelta(hours=created_hours_ago)
        )
        event.refresh_from_db()
        return event

    def recipients(self, delay):
        return [call.args[1] for call in delay.call_args_list]

    def test_a_booking_starting_within_a_day_reminds_guest_and_host(self, delay):
        event = self.booking(starts_in_hours=20)

        self.assertEqual(BookingReminderService.send_due(self.NOW), 1)

        self.assertEqual(self.recipients(delay), [["guest@example.com"], ["host@example.com"]])
        guest_call, host_call = delay.call_args_list
        self.assertIn("Reminder: Intro call", guest_call.args[0])
        self.assertEqual(guest_call.kwargs["booking_id"], str(event.id))
        self.assertIn("manage_url", guest_call.args[3])
        self.assertNotIn("booking_id", host_call.kwargs)
        self.assertEqual(BookingReminder.objects.filter(event=event).count(), 1)

    def test_nobody_is_reminded_twice(self, delay):
        self.booking(starts_in_hours=20)
        BookingReminderService.send_due(self.NOW)
        later = self.NOW + timedelta(minutes=5)
        self.assertEqual(BookingReminderService.send_due(later), 0)
        self.assertEqual(delay.call_count, 2)

    def test_a_booking_further_away_waits_until_it_is_within_a_day(self, delay):
        self.booking(starts_in_hours=30)
        self.assertEqual(BookingReminderService.send_due(self.NOW), 0)
        self.assertEqual(BookingReminderService.send_due(self.NOW + timedelta(hours=7)), 1)

    def test_a_booking_made_inside_the_window_is_not_reminded(self, delay):
        # Made 2 hours ago for 20 hours from now: the confirmation email was the reminder
        self.booking(starts_in_hours=20, created_hours_ago=2)
        self.assertEqual(BookingReminderService.send_due(self.NOW), 0)
        delay.assert_not_called()

    def test_only_confirmed_real_bookings_in_the_future_are_reminded(self, delay):
        self.booking(20, status=BookingStatus.PENDING.value)
        self.booking(20, status=BookingStatus.CANCELLED.value)
        self.booking(20, status=BookingStatus.DECLINED.value)
        self.booking(20, type=EventTypes.UNAVAILABLE.value)
        self.booking(-3)  # already started
        self.assertEqual(BookingReminderService.send_due(self.NOW), 0)
        delay.assert_not_called()

    def test_every_occurrence_of_a_repeating_booking_gets_its_own_reminder(self, delay):
        every_day = "0,1,2,3,4,5,6"
        event = self.booking(
            starts_in_hours=-38,
            frequency=every_day,
            end_recur=(self.NOW + timedelta(days=10)).date(),
        )
        # Today's 18:00 is 10 hours away, tomorrow's is 34 hours away
        self.assertEqual(BookingReminderService.send_due(self.NOW), 1)
        guest_call = delay.call_args_list[0]
        self.assertIn("Monday, 1 July 2030, 18:00", guest_call.args[3]["when"])

        self.assertEqual(BookingReminderService.send_due(self.NOW + timedelta(hours=11)), 1)
        self.assertIn("Tuesday, 2 July 2030, 18:00", delay.call_args_list[2].args[3]["when"])
        self.assertEqual(BookingReminder.objects.filter(event=event).count(), 2)

    def test_a_repeating_booking_that_has_ended_is_left_alone(self, delay):
        self.booking(
            starts_in_hours=-200,
            frequency="0,1,2,3,4,5,6",
            end_recur=(self.NOW - timedelta(days=3)).date(),
        )
        self.assertEqual(BookingReminderService.send_due(self.NOW), 0)

    def test_a_rescheduled_booking_is_reminded_for_its_new_time(self, delay):
        event = self.booking(starts_in_hours=20)
        BookingReminderService.send_due(self.NOW)

        moved = self.NOW + timedelta(hours=22)
        Event.objects.filter(pk=event.pk).update(
            start_date=moved.date(), start_time=moved.time(),
            end_date=moved.date(), end_time=(moved + timedelta(minutes=30)).time(),
            start_at=moved, end_at=moved + timedelta(minutes=30),
        )
        self.assertEqual(BookingReminderService.send_due(self.NOW + timedelta(hours=1)), 1)
        self.assertEqual(BookingReminder.objects.filter(event=event).count(), 2)

    def test_a_failure_to_queue_is_retried_on_the_next_run(self, delay):
        event = self.booking(starts_in_hours=20)
        delay.side_effect = ConnectionError("broker down")
        self.assertEqual(BookingReminderService.send_due(self.NOW), 0)
        self.assertFalse(BookingReminder.objects.filter(event=event).exists())

        delay.side_effect = None
        self.assertEqual(BookingReminderService.send_due(self.NOW + timedelta(minutes=5)), 1)

    @override_settings(REMINDER_LEAD_HOURS=2)
    def test_the_lead_time_is_a_setting(self, delay):
        self.booking(starts_in_hours=20)
        self.assertEqual(BookingReminderService.send_due(self.NOW), 0)
        self.assertEqual(BookingReminderService.send_due(self.NOW + timedelta(hours=19)), 1)

    def test_the_scheduled_task_runs_the_check_and_beat_is_set_to_call_it(self, delay):
        from django.conf import settings
        from event.tasks import send_booking_reminders

        entry = settings.CELERY_BEAT_SCHEDULE["send-booking-reminders"]
        self.assertEqual(entry["task"], send_booking_reminders.name)
        self.assertEqual(send_booking_reminders(), 0)


@patch("dashboard.tasks.email_sender.delay")
class BookingThankYouTests(TestCase):
    """METTON-371: a thank-you a few minutes after a meeting, if host, schedule and booking agree."""

    NOW = datetime(2030, 7, 1, 12, 0, tzinfo=dt_timezone.utc)

    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Host Person",
            thank_you_enabled=True, thank_you_delay_minutes=30,
        )

    def booking(self, ended_minutes_ago=40, length=30, **overrides):
        end = self.NOW - timedelta(minutes=ended_minutes_ago)
        start = end - timedelta(minutes=length)
        fields = {
            "user": self.host,
            "title": "Intro call",
            "type": EventTypes.PUBLIC.value,
            "start_date": start.date(),
            "start_time": start.time(),
            "end_date": end.date(),
            "end_time": end.time(),
            "timezone": "UTC",
            "attendees": "guest@example.com",
        }
        fields.update(overrides)
        return Event.objects.create(**fields)

    def test_a_meeting_that_ended_past_the_wait_gets_a_thank_you_to_the_guest_only(self, delay):
        event = self.booking(ended_minutes_ago=40)

        self.assertEqual(BookingThankYouService.send_due(self.NOW), 1)

        [call] = delay.call_args_list
        self.assertEqual(call.args[1], ["guest@example.com"])
        self.assertIn("Thanks for meeting with Host Person", call.args[0])
        self.assertEqual(call.kwargs["booking_id"], str(event.id))
        context = call.args[3]
        self.assertTrue(
            context["cta_url"].endswith(f"/meet/{self.host.public_id}?calendar={event.calendar.public_id}")
        )
        self.assertEqual(
            BookingReminder.objects.filter(event=event, kind=BookingReminder.Kind.THANK_YOU).count(), 1
        )

    def test_it_waits_for_the_hosts_chosen_time(self, delay):
        self.booking(ended_minutes_ago=20)  # wait is 30
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)
        self.assertEqual(BookingThankYouService.send_due(self.NOW + timedelta(minutes=10)), 1)

    def test_nobody_is_thanked_twice(self, delay):
        self.booking()
        BookingThankYouService.send_due(self.NOW)
        self.assertEqual(BookingThankYouService.send_due(self.NOW + timedelta(minutes=5)), 0)
        self.assertEqual(delay.call_count, 1)

    def test_it_is_off_until_the_host_turns_it_on(self, delay):
        User.objects.filter(pk=self.host.pk).update(thank_you_enabled=False)
        self.booking()
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)
        delay.assert_not_called()

    def test_a_booking_can_opt_out_on_its_own(self, delay):
        self.booking(skip_thank_you=True)
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)

    def test_a_schedule_can_opt_out_all_its_bookings(self, delay):
        schedule = Schedule.objects.create(user=self.host, is_default=True)
        ScheduleBookingRules.objects.create(schedule=schedule, send_thank_you=False)
        self.booking()
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)

    def test_a_schedule_that_allows_it_does_not_block_it(self, delay):
        schedule = Schedule.objects.create(user=self.host, is_default=True)
        ScheduleBookingRules.objects.create(schedule=schedule, send_thank_you=True)
        self.booking()
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 1)

    def test_only_confirmed_real_meetings_are_thanked(self, delay):
        self.booking(status=BookingStatus.CANCELLED.value)
        self.booking(status=BookingStatus.PENDING.value)
        self.booking(status=BookingStatus.DECLINED.value)
        self.booking(type=EventTypes.UNAVAILABLE.value)
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)

    def test_a_meeting_still_in_progress_is_not_thanked(self, delay):
        self.booking(ended_minutes_ago=-10)
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)

    def test_a_meeting_long_over_is_not_thanked_late(self, delay):
        self.booking(ended_minutes_ago=60 * 30)  # 30 hours ago, limit is 24
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)

    def test_each_occurrence_of_a_repeating_meeting_is_thanked_once(self, delay):
        # Every day at 10:00-10:30 UTC, first held three days ago
        first = self.NOW - timedelta(days=3)
        event = Event.objects.create(
            user=self.host, title="Standup", type=EventTypes.PUBLIC.value,
            start_date=first.date(), start_time=time(10, 0),
            end_date=first.date(), end_time=time(10, 30), timezone="UTC",
            attendees="guest@example.com",
            frequency="0,1,2,3,4,5,6", end_recur=(self.NOW + timedelta(days=5)).date(),
        )
        # At 12:00 today's 10:30 end is 90 minutes old; yesterday's is over a day old
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 1)
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)
        # The next day's meeting is thanked the next day, once
        self.assertEqual(BookingThankYouService.send_due(self.NOW + timedelta(days=1)), 1)
        self.assertEqual(
            BookingReminder.objects.filter(event=event, kind=BookingReminder.Kind.THANK_YOU).count(), 2
        )

    def test_a_reminder_and_a_thank_you_for_the_same_time_do_not_block_each_other(self, delay):
        event = self.booking()
        start = event.start_at
        BookingReminder.objects.create(event=event, occurrence_start=start, kind=BookingReminder.Kind.REMINDER)
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 1)

    def test_a_failure_to_queue_is_retried(self, delay):
        event = self.booking()
        delay.side_effect = ConnectionError("broker down")
        self.assertEqual(BookingThankYouService.send_due(self.NOW), 0)
        self.assertFalse(BookingReminder.objects.filter(event=event).exists())
        delay.side_effect = None
        self.assertEqual(BookingThankYouService.send_due(self.NOW + timedelta(minutes=5)), 1)

    def test_the_scheduled_task_is_wired_to_beat(self, delay):
        from django.conf import settings
        from event.tasks import send_booking_thank_yous

        self.assertEqual(
            settings.CELERY_BEAT_SCHEDULE["send-booking-thank-yous"]["task"], send_booking_thank_yous.name
        )
        self.assertEqual(send_booking_thank_yous(), 0)


class ThankYouSettingsTests(APITestCase):
    """The host's switch and wait time, the schedule's switch, and the per-booking switch."""

    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123", name="Host")
        self.client.force_authenticate(self.host)

    def booking(self, user=None):
        return Event.objects.create(
            user=user or self.host, title="Call", type=EventTypes.PUBLIC.value,
            start_date=date(2030, 7, 1), start_time=time(9, 0),
            end_date=date(2030, 7, 1), end_time=time(9, 30),
            timezone="UTC", attendees="guest@example.com",
        )

    def test_it_starts_off_with_a_30_minute_wait(self):
        data = self.client.get("/api/v1/identity/user/profile").json()["data"]
        self.assertEqual(data["thank_you_enabled"], False)
        self.assertEqual(data["thank_you_delay_minutes"], 30)

    def test_the_host_turns_it_on_and_picks_a_wait_between_5_and_60_minutes(self):
        for minutes in (5, 45, 60):
            response = self.client.patch(
                "/api/v1/identity/user/profile",
                {"thank_you_enabled": True, "thank_you_delay_minutes": minutes},
                format="json",
            )
            self.assertEqual(response.status_code, 200, minutes)
        self.host.refresh_from_db()
        self.assertTrue(self.host.thank_you_enabled)
        self.assertEqual(self.host.thank_you_delay_minutes, 60)

    def test_a_wait_outside_5_to_60_minutes_is_refused(self):
        for minutes in (0, 4, 61, 1440, -5):
            response = self.client.patch(
                "/api/v1/identity/user/profile", {"thank_you_delay_minutes": minutes}, format="json"
            )
            self.assertEqual(response.status_code, 400, minutes)
        self.host.refresh_from_db()
        self.assertEqual(self.host.thank_you_delay_minutes, 30)

    def test_the_schedule_switch_is_saved_and_returned(self):
        response = self.client.patch(
            "/api/v1/event/schedule/", {"booking_rules": {"send_thank_you": False}}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        rules = response.json()["data"]["schedule"]["booking_rules"]
        self.assertFalse(rules["send_thank_you"])

    def test_the_host_turns_it_off_and_on_for_one_booking(self):
        booking = self.booking()
        url = f"/api/v1/event/bookings/{booking.id}/thank-you/"

        response = self.client.patch(url, {"skip": True}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["data"]["booking"]["skip_thank_you"])
        booking.refresh_from_db()
        self.assertTrue(booking.skip_thank_you)

        self.client.patch(url, {"skip": False}, format="json")
        booking.refresh_from_db()
        self.assertFalse(booking.skip_thank_you)

    def test_someone_elses_booking_cannot_be_changed(self):
        other = User.objects.create_user(email="other@example.com", password="password123")
        booking = self.booking(user=other)
        response = self.client.patch(
            f"/api/v1/event/bookings/{booking.id}/thank-you/", {"skip": True}, format="json"
        )
        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertFalse(booking.skip_thank_you)

    def test_the_skip_value_is_required_and_signed_out_visitors_are_refused(self):
        booking = self.booking()
        url = f"/api/v1/event/bookings/{booking.id}/thank-you/"
        self.assertEqual(self.client.patch(url, {}, format="json").status_code, 422)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.patch(url, {"skip": True}, format="json").status_code, 401)


class WaitlistTests(APITestCase):
    def setUp(self):
        caches["throttle"].clear()
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        schedule, _ = Schedule.objects.get_or_create(
            user=self.host, is_default=True, defaults={"timezone": "UTC"}
        )
        schedule.timezone = "UTC"
        schedule.save()
        schedule.weekly_hours.all().delete()
        # One half-hour slot a day, so a single booking fills a day
        for day in range(7):
            ScheduleWeeklyHours.objects.create(
                schedule=schedule, day_of_week=day, start_time=time(10, 0), end_time=time(10, 30)
            )
        self.day = date.today() + timedelta(days=5)
        self.url = f"/api/v1/event/{self.host.public_id}/waitlist/"
        send = patch("dashboard.tasks.email_sender.delay")
        self.send = send.start()
        self.addCleanup(send.stop)

    def book(self, email="first@example.com"):
        return Event.objects.create(
            user=self.host,
            start_date=self.day,
            start_time=time(10, 0),
            end_date=self.day,
            end_time=time(10, 30),
            timezone="UTC",
            type=EventTypes.PUBLIC.value,
            attendees=email,
        )

    def join(self, email="wait@example.com", day=None):
        return self.client.post(
            self.url,
            {"email": email, "date": str(day or self.day), "user_timezone": "UTC", "duration": 30},
            format="json",
        )

    def told(self):
        return [call.args[1] for call in self.send.call_args_list if "opened up" in call.args[0]]

    def cancel(self, booking):
        with self.captureOnCommitCallbacks(execute=True):
            BookingService.cancel_booking(booking, cancelled_by="host")

    def test_only_a_full_day_can_be_joined_and_only_once(self):
        self.assertEqual(self.join().status_code, 409)
        self.book()

        self.assertEqual(self.join().status_code, 201)
        self.assertEqual(self.join("WAIT@example.com").status_code, 201)
        self.assertEqual(WaitlistEntry.objects.count(), 1)

    def test_a_day_the_host_does_not_work_is_not_full(self):
        ScheduleWeeklyHours.objects.all().delete()
        self.assertEqual(self.join().status_code, 409)

    def test_slots_say_which_times_are_taken(self):
        self.book()
        url = f"/api/v1/event/{self.host.public_id}/slots/?start={self.day}&end={self.day}"

        data = self.client.get(url + "&include_taken=1").json()["data"]
        self.assertEqual((len(data["slots"]), len(data["taken"])), (0, 1))
        self.assertNotIn("taken", self.client.get(url).json()["data"])

    def test_a_cancellation_emails_only_the_first_in_line(self):
        booking = self.book()
        self.join("one@example.com")
        self.join("two@example.com")

        self.cancel(booking)

        self.assertEqual(self.told(), [["one@example.com"]])
        self.assertIsNone(WaitlistEntry.objects.get(email="two@example.com").notified_at)
        # The next cancellation of that day goes to the next person
        self.cancel(self.book())
        self.assertEqual(self.told()[-1], ["two@example.com"])

    def test_nothing_is_sent_while_the_day_is_still_full(self):
        booking = self.book()
        self.join()
        self.book("also@example.com")

        self.cancel(booking)

        self.assertEqual(self.told(), [])

    def test_calling_off_a_pending_booking_frees_nothing(self):
        self.book()
        self.join()
        pending = self.book("p@example.com")
        pending.status = BookingStatus.PENDING.value
        pending.save()

        self.cancel(pending)

        self.assertEqual(self.told(), [])

    def test_a_failed_send_keeps_the_guest_in_line(self):
        booking = self.book()
        self.join()
        self.send.side_effect = ConnectionError("broker down")

        self.cancel(booking)

        self.assertIsNone(WaitlistEntry.objects.get().notified_at)

    def test_booking_the_day_takes_the_guest_off_the_list(self):
        self.book()
        self.join("w@example.com")
        booking = self.book("w@example.com")

        with self.captureOnCommitCallbacks(execute=True):
            BookingService.notify_new_booking(booking)

        self.assertFalse(WaitlistEntry.objects.exists())

    def test_joining_is_rate_limited(self):
        self.book()
        codes = [self.join(f"g{n}@example.com").status_code for n in range(11)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(codes.count(201), 10)


class ReviewTests(APITestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", password="password123", name="Ada"
        )
        self.host.review_requests_enabled = True
        self.host.save()
        self.other = User.objects.create_user(email="other@example.com", password="password123")
        send = patch("dashboard.tasks.email_sender.delay")
        self.send = send.start()
        self.addCleanup(send.stop)

    def book(self, hours_ago=3, email="guest@example.com", **extra):
        start = (timezone.now() - timedelta(hours=hours_ago)).replace(second=0, microsecond=0)
        end = start + timedelta(minutes=30)
        return Event.objects.create(
            user=self.host,
            start_date=start.date(),
            start_time=start.time(),
            end_date=end.date(),
            end_time=end.time(),
            timezone="UTC",
            type=EventTypes.PUBLIC.value,
            attendees=email,
            **extra,
        )

    def url(self, booking):
        return "/api/v1/event/review/" + ReviewService.review_url(booking).rsplit("/", 1)[1] + "/"

    def test_a_finished_meeting_gets_one_request(self):
        self.book()

        self.assertEqual(ReviewService.send_due(), 1)
        self.assertEqual(ReviewService.send_due(), 0)
        self.assertEqual(self.send.call_args.args[1], ["guest@example.com"])

    def test_no_request_when_off_too_soon_or_cancelled(self):
        self.book(hours_ago=1)  # ended half an hour ago: too soon
        self.book(status=BookingStatus.CANCELLED.value)
        self.book(hours_ago=72)  # long ago
        self.assertEqual(ReviewService.send_due(), 0)

        self.book()
        self.host.review_requests_enabled = False
        self.host.save()
        self.assertEqual(ReviewService.send_due(), 0)

    def test_a_regular_is_not_asked_after_every_visit(self):
        self.book(hours_ago=5)
        self.book(hours_ago=3)

        self.assertEqual(ReviewService.send_due(), 1)

    def test_a_guest_who_never_answers_is_asked_twice_and_no_more(self):
        def a_month_passes():
            BookingReminder.objects.update(sent_at=F("sent_at") - timedelta(days=31))

        for expected in (1, 1, 0, 0):
            self.book()
            self.assertEqual(ReviewService.send_due(), expected)
            a_month_passes()

    def test_a_similar_address_does_not_use_up_the_requests(self):
        self.book(email="joann@example.com")
        ReviewService.send_due()
        self.book(email="ann@example.com")

        self.assertEqual(ReviewService.send_due(), 1)

    def test_the_link_takes_one_review_and_publishes_it_at_once(self):
        booking = self.book()
        public = f"/api/v1/event/{self.host.public_id}/reviews/"

        self.assertTrue(self.client.get(self.url(booking)).json()["data"]["can_review"])
        first = self.client.post(self.url(booking), {"rating": 1, "text": "Late"}, format="json")
        again = self.client.post(self.url(booking), {"rating": 5}, format="json")

        self.assertEqual((first.status_code, again.status_code), (201, 409))
        data = self.client.get(public).json()["data"]
        self.assertEqual((data["count"], data["average"]), (1, 1.0))
        self.assertEqual(
            sorted(data["reviews"][0]), ["author_name", "created_at", "rating", "text"]
        )

    def test_a_review_hidden_by_metton_is_not_shown_or_counted(self):
        Review.objects.create(
            host=self.host, booking=self.book(), rating=1, status=Review.Status.HIDDEN
        )

        data = self.client.get(f"/api/v1/event/{self.host.public_id}/reviews/").json()["data"]

        self.assertEqual((data["count"], data["reviews"]), (0, []))

    def test_a_no_show_mark_cannot_silence_a_guest(self):
        booking = self.book(no_show=True)

        self.assertEqual(ReviewService.send_due(), 1)
        response = self.client.post(self.url(booking), {"rating": 1}, format="json")
        self.assertEqual(response.status_code, 201)

    def test_a_host_cannot_review_themselves(self):
        booking = self.book(email="HOST@example.com")

        response = self.client.post(self.url(booking), {"rating": 5}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(ReviewService.send_due(), 0)

    def test_bad_links_ratings_and_unfinished_meetings_are_refused(self):
        future = self.book(hours_ago=-24)
        self.assertEqual(
            self.client.post(self.url(future), {"rating": 5}, format="json").status_code, 409
        )
        self.assertEqual(
            self.client.post(self.url(self.book()), {"rating": 6}, format="json").status_code, 422
        )
        self.assertNotEqual(self.client.get("/api/v1/event/review/forged/").status_code, 200)

    def test_the_host_can_read_but_not_change_their_reviews(self):
        review = Review.objects.create(host=self.host, booking=self.book(), rating=2)
        self.client.force_authenticate(self.host)

        listed = self.client.get("/api/v1/event/reviews/").json()["data"]["reviews"]
        change = self.client.patch(
            f"/api/v1/event/reviews/{review.id}/", {"status": "hidden"}, format="json"
        )

        self.assertEqual([item["rating"] for item in listed], [2])
        self.assertEqual(change.status_code, 404)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get("/api/v1/event/reviews/").json()["data"]["reviews"], [])

    def test_the_host_switches_requests_on_and_off(self):
        self.client.force_authenticate(self.host)

        self.client.patch("/api/v1/event/reviews/", {"ask_for_reviews": False}, format="json")

        self.assertFalse(
            self.client.get("/api/v1/event/reviews/").json()["data"]["ask_for_reviews"]
        )


class DashboardViewTests(APITestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        self.other = User.objects.create_user(email="other@example.com", password="password123")

    def _booking(self, days, user=None, status=BookingStatus.CONFIRMED.value):
        day = (timezone.now() + timedelta(days=days)).date()
        return Event.objects.create(
            user=user or self.host,
            start_date=day,
            start_time=time(10, 0),
            end_date=day,
            end_time=time(10, 30),
            timezone="UTC",
            attendees="guest@example.com",
            status=status,
        )

    def test_counts_only_the_hosts_own_live_bookings(self):
        self._booking(-400)
        self._booking(5)
        self._booking(6, status=BookingStatus.PENDING.value)
        self._booking(7, status=BookingStatus.CANCELLED.value)
        self._booking(5, user=self.other)
        self.client.force_authenticate(user=self.host)

        data = self.client.get("/api/v1/event/dashboard/").json()["data"]

        self.assertEqual((data["total"], data["upcoming"], data["pending"]), (2, 2, 1))
        self.assertEqual(len(data["months"]), 6)

    def test_months_run_oldest_to_newest_across_a_new_year(self):
        booking = self._booking(0)
        booking.start_date = booking.end_date = datetime(2029, 12, 31).date()
        booking.save()

        months = DashboardService.stats(
            self.host, now=datetime(2030, 2, 15, tzinfo=dt_timezone.utc)
        )["months"]

        self.assertEqual(months[0]["month"], "2029-09")
        self.assertEqual(months[-1]["month"], "2030-02")
        self.assertEqual(months[3], {"month": "2029-12", "bookings": 1})

    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/v1/event/dashboard/").status_code, 401)


@patch("dashboard.tasks.email_sender.delay")
class EventTypeTests(APITestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        self.other = User.objects.create_user(email="other@example.com", password="password123")
        open_all_hours(ScheduleService.get_or_create_default_for_user(self.host))

    def _type(self, user=None, **overrides):
        values = {"name": "Intro", "duration_minutes": 30, **overrides}
        return EventType.objects.create(user=user or self.host, **values)

    def _book(self, event_type, end_time="10:30:00"):
        self.client.force_authenticate(user=None)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"/api/v1/event/{self.host.public_id}/book/",
                {
                    "start_date": "2030-01-08",
                    "start_time": "10:00:00",
                    "end_date": "2030-01-08",
                    "end_time": end_time,
                    "title": "Ada Guest",
                    "email": "guest@example.com",
                    "user_timezone": "UTC",
                    "event_type": str(event_type.pk),
                },
                format="json",
            )

    def test_host_creates_changes_and_deletes_a_type(self, mock_delay):
        self.client.force_authenticate(user=self.host)

        created = self.client.post(
            "/api/v1/event/types/", {"name": "Coaching", "duration_minutes": 60}, format="json"
        )
        self.assertEqual(created.status_code, 201)
        data = created.json()["data"]["event_type"]
        self.assertTrue(data["booking_url"].endswith(f"?type={data['id']}"))

        url = f"/api/v1/event/types/{data['id']}/"
        changed = self.client.patch(url, {"is_active": False}, format="json")
        self.assertFalse(changed.json()["data"]["event_type"]["is_active"])
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertFalse(EventType.objects.exists())

    def test_length_is_limited(self, mock_delay):
        self.client.force_authenticate(user=self.host)

        response = self.client.post(
            "/api/v1/event/types/", {"name": "Blink", "duration_minutes": 1}, format="json"
        )

        self.assertEqual(response.status_code, 422)

    def test_only_so_many_types(self, mock_delay):
        for _ in range(20):
            self._type()
        self.client.force_authenticate(user=self.host)

        response = self.client.post(
            "/api/v1/event/types/", {"name": "More", "duration_minutes": 30}, format="json"
        )

        self.assertEqual(response.status_code, 422)

    def test_someone_elses_type_cannot_be_touched(self, mock_delay):
        event_type = self._type()
        self.client.force_authenticate(user=self.other)
        url = f"/api/v1/event/types/{event_type.pk}/"

        self.assertEqual(self.client.patch(url, {"name": "x"}).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(
            self.client.get("/api/v1/event/types/").json()["data"]["event_types"], []
        )

    def test_booking_page_lists_only_active_types(self, mock_delay):
        self._type()
        self._type(name="Old", is_active=False)

        response = self.client.get(f"/api/v1/event/{self.host.public_id}/public-profile/")

        [listed] = response.json()["data"]["event_types"]
        self.assertEqual(listed["name"], "Intro")

    def test_booking_a_type_records_it_and_names_the_booking(self, mock_delay):
        event_type = self._type()

        response = self._book(event_type)

        self.assertEqual(response.status_code, 201)
        booking = Event.objects.get()
        self.assertEqual(booking.event_type, event_type)
        self.assertEqual(booking.title, "Intro: Ada Guest")
        event_type.delete()
        booking.refresh_from_db()
        self.assertIsNone(booking.event_type)

    def test_booking_must_be_the_types_length(self, mock_delay):
        response = self._book(self._type(), end_time="11:00:00")

        self.assertEqual(response.status_code, 422)
        self.assertFalse(Event.objects.exists())

    def test_switched_off_or_foreign_types_cannot_be_booked(self, mock_delay):
        self.assertEqual(self._book(self._type(is_active=False)).status_code, 404)
        self.assertEqual(self._book(self._type(user=self.other)).status_code, 404)
