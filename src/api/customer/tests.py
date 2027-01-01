import importlib
from datetime import date, time, timedelta

from django.apps import apps
from rest_framework import status
from rest_framework.test import APITestCase

from customer.models import Contact, ContactTag
from event.enums import BookingStatus, EventTypes
from event.models import Event
from event.services import BookingService
from identity.models.user import User


def make_booking(host, email="guest@example.com", days=1, **extra):
    day = date.today() + timedelta(days=days)
    return Event.objects.create(
        user=host,
        start_date=day,
        start_time=time(10, 0),
        end_date=day,
        end_time=time(10, 30),
        timezone="UTC",
        type=EventTypes.PUBLIC.value,
        attendees=email,
        **extra,
    )


class GuestTestCase(APITestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="password123")
        self.other = User.objects.create_user(email="other@example.com", password="password123")
        self.client.force_authenticate(self.host)

    def add(self, **data):
        response = self.client.post("/api/v1/guests/", data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.json())
        return response.json()["data"]["guest"]


class BookingMakesContactTests(GuestTestCase):
    def test_a_booking_creates_the_guest_once_whatever_the_capitals(self):
        for email, days in (("Ada@Example.com", 1), ("ada@example.com", 2)):
            booking = make_booking(self.host, email, days)
            with self.captureOnCommitCallbacks(execute=True):
                BookingService.notify_new_booking(booking)

        contact = Contact.objects.get(owner=self.host)
        self.assertEqual(contact.email, "ada@example.com")
        self.assertEqual(contact.bookings.count(), 2)

    def test_the_hosts_own_address_is_not_a_guest(self):
        booking = make_booking(self.host, "host@example.com")
        with self.captureOnCommitCallbacks(execute=True):
            BookingService.notify_new_booking(booking)

        self.assertFalse(Contact.objects.exists())

    def test_the_backfill_picks_up_older_bookings(self):
        make_booking(self.host, "a@x.com, b@x.com")
        migration = importlib.import_module("customer.migrations.0002_backfill_contacts")

        migration.backfill(apps, None)
        migration.backfill(apps, None)

        self.assertEqual(
            sorted(Contact.objects.values_list("email", flat=True)), ["a@x.com", "b@x.com"]
        )


class GuestApiTests(GuestTestCase):
    def test_adding_a_guest_links_only_bookings_with_exactly_that_address(self):
        make_booking(self.host, "ann@x.com")
        make_booking(self.host, "joann@x.com", days=2)
        make_booking(self.other, "ann@x.com", days=3)

        guest = self.add(email="Ann@x.com")

        self.assertEqual(guest["booking_count"], 1)

    def test_figures_count_confirmed_cancelled_upcoming_and_last_seen(self):
        past = make_booking(self.host, days=-3)
        make_booking(self.host, days=3)
        make_booking(self.host, days=4, status=BookingStatus.CANCELLED.value)
        make_booking(self.host, days=5, status=BookingStatus.DECLINED.value)

        guest = self.add(email="guest@example.com", tags=["VIP", "Coaching"])

        self.assertEqual(guest["booking_count"], 2)
        self.assertEqual(guest["cancelled_count"], 1)
        self.assertEqual(guest["upcoming_count"], 1)
        self.assertEqual(guest["last_booking_at"][:10], str(past.start_date))

    def test_the_same_email_twice_is_refused(self):
        self.add(email="a@x.com")
        response = self.client.post("/api/v1/guests/", {"email": "A@x.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_list_searches_filters_by_tag_and_sorts(self):
        self.add(email="zed@x.com", name="Zed", company="Acme")
        self.add(email="amy@x.com", name="Amy", tags=["VIP"])

        def emails(query=""):
            data = self.client.get(f"/api/v1/guests/{query}").json()["data"]
            return [guest["email"] for guest in data["guests"]]

        self.assertEqual(emails("?sort=name"), ["amy@x.com", "zed@x.com"])
        self.assertEqual(emails("?q=acme"), ["zed@x.com"])
        self.assertEqual(emails("?tag=vip"), ["amy@x.com"])
        self.assertEqual(self.client.get("/api/v1/guests/").json()["data"]["tags"], ["VIP"])
        self.assertEqual(self.client.get("/api/v1/guests/?sort=nope").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/guests/?limit=0").status_code, 422)

    def test_editing_tags_reuses_them_and_drops_unused_ones(self):
        guest = self.add(email="a@x.com", tags=["VIP"])
        url = f"/api/v1/guests/{guest['id']}/"

        response = self.client.patch(url, {"name": "Al", "tags": ["vip", "New"]}, format="json")
        self.assertEqual(response.json()["data"]["guest"]["tags"], ["New", "VIP"])

        self.client.patch(url, {"tags": []}, format="json")
        self.assertFalse(ContactTag.objects.exists())

    def test_another_hosts_guest_is_not_found_and_not_listed(self):
        guest = self.add(email="a@x.com")
        self.client.force_authenticate(self.other)
        url = f"/api/v1/guests/{guest['id']}/"

        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {"name": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/guests/").json()["data"]["total"], 0)

    def test_deleting_a_guest_keeps_the_bookings(self):
        booking = make_booking(self.host, "a@x.com")
        guest = self.add(email="a@x.com")

        self.client.delete(f"/api/v1/guests/{guest['id']}/")

        self.assertFalse(Contact.objects.exists())
        self.assertTrue(Event.objects.filter(pk=booking.pk).exists())

    def test_signed_out_visitors_get_nothing(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/v1/guests/").status_code, 401)
