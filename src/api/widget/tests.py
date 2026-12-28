from datetime import date, timedelta
from unittest.mock import patch

from django.core.cache import caches
from django.test import SimpleTestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from event.enums import CalendarKind
from event.models import Calendar
from identity.models.user import User
from widget.exceptions import InvalidOriginError
from widget.models import WidgetKey
from widget.services import WidgetKeyService, WidgetOriginService
from widget.throttles import WidgetBookThrottle, WidgetKeyBookThrottle, WidgetReadThrottle

SITE = "https://shop.example.com"
# Stands in for the real booking answer; these tests are about who may call, not about booking itself.
SERIALIZED = patch("widget.views.widget_book_view.BookingSerializer", return_value=type("S", (), {"data": {}})())


def make_user(email="host@example.com"):
    return User.objects.create_user(email=email, password="a-long-test-password", name="Host", is_active=True)


class OriginNormalizeTests(SimpleTestCase):
    def test_cleans_case_slash_and_default_port(self):
        self.assertEqual(WidgetOriginService.normalize("HTTPS://Shop.Example.com:443/"), SITE)

    def test_keeps_a_non_default_port(self):
        self.assertEqual(WidgetOriginService.normalize("https://example.com:8443"), "https://example.com:8443")

    def test_plain_http_only_for_local_testing(self):
        self.assertEqual(WidgetOriginService.normalize("http://localhost:4000"), "http://localhost:4000")
        with self.assertRaises(InvalidOriginError):
            WidgetOriginService.normalize("http://example.com")

    def test_refuses_paths_wildcards_and_junk(self):
        for bad in ["https://example.com/page", "https://*.example.com", "example.com", "", "ftp://example.com",
                    "https://user@example.com", "https://example.com?x=1"]:
            with self.subTest(bad=bad), self.assertRaises(InvalidOriginError):
                WidgetOriginService.normalize(bad)


class KeyManagementTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_authenticate(self.user)

    def create(self, **extra):
        return self.client.post("/api/v1/widget/keys/", {"name": "Main site", **extra}, format="json")

    def test_create_gives_a_key_with_default_options(self):
        response = self.create(allowed_origins=[SITE + "/"])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        key = response.json()["data"]["key"]
        self.assertTrue(key["key"].startswith("wk_"))
        self.assertEqual(key["allowed_origins"], [SITE])
        self.assertEqual(key["options"]["mode"], "inline")
        self.assertEqual(key["options"]["button_text"], "Book a time")

    def test_bad_website_or_option_is_refused(self):
        self.assertEqual(self.create(allowed_origins=["not a site"]).status_code, 422)
        self.assertEqual(self.create(options={"color": "red"}).status_code, 422)
        self.assertEqual(self.create(options={"radius": 99}).status_code, 422)

    def test_limit_of_active_keys(self):
        for _ in range(10):
            self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 422)

    def test_list_shows_only_own_active_keys(self):
        self.create()
        other = WidgetKeyService.create(make_user("other@example.com"), {"name": "Theirs"})
        gone = WidgetKeyService.create(self.user, {"name": "Old"})
        WidgetKeyService.revoke(gone)
        keys = self.client.get("/api/v1/widget/keys/").json()["data"]["keys"]
        self.assertEqual([k["name"] for k in keys], ["Main site"])
        self.assertNotIn(other.key, [k["key"] for k in keys])

    def test_update_merges_options_and_replaces_origins(self):
        key_id = self.create(options={"color": "#112233"}).json()["data"]["key"]["id"]
        response = self.client.patch(
            f"/api/v1/widget/keys/{key_id}/",
            {"allowed_origins": [SITE], "options": {"button_text": "Reserve"}},
            format="json",
        )
        key = response.json()["data"]["key"]
        self.assertEqual(key["options"]["button_text"], "Reserve")
        self.assertEqual(key["options"]["color"], "#112233")
        self.assertEqual(key["allowed_origins"], [SITE])

    def test_cannot_touch_someone_elses_key(self):
        theirs = WidgetKeyService.create(make_user("other@example.com"), {"name": "Theirs"})
        for method in (self.client.get, self.client.delete):
            self.assertEqual(method(f"/api/v1/widget/keys/{theirs.id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/v1/widget/keys/{theirs.id}/regenerate/").status_code, 404)

    def test_calendar_must_be_the_hosts_own(self):
        other_calendar = Calendar.objects.create(
            name="Theirs", kind=CalendarKind.PERSONAL.value, owner=make_user("other@example.com")
        )
        self.assertEqual(self.create(options={"calendar": str(other_calendar.public_id)}).status_code, 422)

    def test_must_be_signed_in(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/v1/widget/keys/").status_code, 401)

    def test_regenerate_kills_the_old_key_and_delete_turns_it_off(self):
        created = self.create(allowed_origins=[SITE]).json()["data"]["key"]
        old = created["key"]
        new = self.client.post(f"/api/v1/widget/keys/{created['id']}/regenerate/").json()["data"]["key"]["key"]
        self.assertNotEqual(old, new)
        self.assertEqual(self.client.get(f"/api/v1/widget/{old}/config/", HTTP_ORIGIN=SITE).status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/widget/{new}/config/", HTTP_ORIGIN=SITE).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/v1/widget/keys/{created['id']}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/widget/{new}/config/", HTTP_ORIGIN=SITE).status_code, 404)


@override_settings(FRONTEND_BASE_URL="http://localhost:4000")
class PublicWidgetTests(APITestCase):
    def setUp(self):
        caches["throttle"].clear()
        self.host = make_user()
        self.widget_key = WidgetKeyService.create(self.host, {"name": "Site", "allowed_origins": [SITE]})
        self.base = f"/api/v1/widget/{self.widget_key.key}"

    def slots_url(self, days=7):
        start = date.today() + timedelta(days=1)
        return f"{self.base}/slots/?start={start}&end={start + timedelta(days=days)}"

    def booking_body(self, **extra):
        day = date.today() + timedelta(days=3)
        return {
            "start_date": str(day), "start_time": "10:00", "end_date": str(day), "end_time": "10:30",
            "email": "guest@example.com", "user_timezone": "UTC", **extra,
        }

    # --- who may call
    def test_approved_website_gets_config(self):
        response = self.client.get(f"{self.base}/config/", HTTP_ORIGIN=SITE)
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["profile"]["name"], "Host")
        self.assertEqual(data["options"]["mode"], "inline")

    def test_other_website_is_refused(self):
        response = self.client.get(f"{self.base}/config/", HTTP_ORIGIN="https://evil.example.org")
        self.assertEqual(response.status_code, 403)

    def test_no_website_given_is_refused(self):
        self.assertEqual(self.client.get(f"{self.base}/config/").status_code, 403)

    def test_referer_is_used_when_origin_is_missing(self):
        response = self.client.get(f"{self.base}/config/", HTTP_REFERER=SITE + "/book/now?x=1")
        self.assertEqual(response.status_code, 200)

    def test_our_own_site_is_always_approved_for_the_preview(self):
        response = self.client.get(f"{self.base}/config/", HTTP_ORIGIN="http://localhost:4000")
        self.assertEqual(response.status_code, 200)

    def test_unknown_key_is_404(self):
        self.assertEqual(self.client.get("/api/v1/widget/wk_nope/config/", HTTP_ORIGIN=SITE).status_code, 404)

    def test_key_of_a_deactivated_host_stops_working(self):
        User.objects.filter(pk=self.host.pk).update(is_active=False)
        self.assertEqual(self.client.get(f"{self.base}/config/", HTTP_ORIGIN=SITE).status_code, 404)

    def test_use_is_recorded(self):
        self.client.get(f"{self.base}/config/", HTTP_ORIGIN=SITE)
        self.widget_key.refresh_from_db()
        self.assertIsNotNone(self.widget_key.last_used_at)

    # --- slots
    def test_slots_come_back_for_an_approved_website(self):
        response = self.client.get(self.slots_url(), HTTP_ORIGIN=SITE)
        self.assertEqual(response.status_code, 200)
        self.assertIn("slots", response.json()["data"])

    def test_slots_refused_for_other_website(self):
        self.assertEqual(self.client.get(self.slots_url(), HTTP_ORIGIN="https://evil.example.org").status_code, 403)

    def test_slots_range_is_capped(self):
        self.assertEqual(self.client.get(self.slots_url(days=400), HTTP_ORIGIN=SITE).status_code, 422)

    def test_slots_reject_bad_dates_and_duration(self):
        self.assertEqual(self.client.get(f"{self.base}/slots/?start=x&end=y", HTTP_ORIGIN=SITE).status_code, 422)
        self.assertEqual(self.client.get(self.slots_url() + "&duration=5", HTTP_ORIGIN=SITE).status_code, 422)

    # --- booking
    def test_booking_from_approved_website_is_created(self):
        with patch("event.services.booking_service.BookingService.create_booking") as create, SERIALIZED:
            create.return_value = self._fake_booking()
            response = self.client.post(f"{self.base}/book/", self.booking_body(), format="json", HTTP_ORIGIN=SITE)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(create.call_args[0][0], self.host)

    def test_booking_from_other_website_is_refused(self):
        with patch("event.services.booking_service.BookingService.create_booking") as create, SERIALIZED:
            response = self.client.post(
                f"{self.base}/book/", self.booking_body(), format="json", HTTP_ORIGIN="https://evil.example.org"
            )
        self.assertEqual(response.status_code, 403)
        create.assert_not_called()

    def test_invalid_booking_is_422(self):
        response = self.client.post(f"{self.base}/book/", {"email": "nope"}, format="json", HTTP_ORIGIN=SITE)
        self.assertEqual(response.status_code, 422)

    def test_booking_uses_the_calendar_chosen_for_the_widget(self):
        calendar = Calendar.objects.create(name="Mine", kind=CalendarKind.PERSONAL.value, owner=self.host)
        WidgetKeyService.update(self.widget_key, {"options": {"calendar": str(calendar.public_id)}})
        with patch("event.services.booking_service.BookingService.create_booking") as create, SERIALIZED:
            create.return_value = self._fake_booking()
            self.client.post(f"{self.base}/book/", self.booking_body(), format="json", HTTP_ORIGIN=SITE)
        self.assertEqual(create.call_args.kwargs["calendar"], calendar)

    def test_deleted_calendar_is_an_error_not_a_silent_fallback(self):
        WidgetKey.objects.filter(pk=self.widget_key.pk).update(
            options={"calendar": "11111111-1111-1111-1111-111111111111"}
        )
        self.assertEqual(self.client.get(self.slots_url(), HTTP_ORIGIN=SITE).status_code, 404)

    # --- rate limits
    def test_one_visitor_is_limited_on_bookings(self):
        with patch.object(WidgetBookThrottle, "rate", "2/hour"), patch(
            "event.services.booking_service.BookingService.create_booking"
        ) as create, SERIALIZED:
            create.return_value = self._fake_booking()
            codes = [
                self.client.post(f"{self.base}/book/", self.booking_body(), format="json", HTTP_ORIGIN=SITE).status_code
                for _ in range(3)
            ]
        self.assertEqual(codes, [201, 201, 429])

    def test_a_whole_key_is_limited_across_visitors(self):
        with patch.object(WidgetKeyBookThrottle, "rate", "2/hour"), patch(
            "event.services.booking_service.BookingService.create_booking"
        ) as create, SERIALIZED:
            create.return_value = self._fake_booking()
            codes = [
                self.client.post(
                    f"{self.base}/book/", self.booking_body(), format="json", HTTP_ORIGIN=SITE,
                    REMOTE_ADDR=f"10.0.0.{n}",
                ).status_code
                for n in range(3)
            ]
        self.assertEqual(codes, [201, 201, 429])

    def test_reads_are_limited(self):
        with patch.object(WidgetReadThrottle, "rate", "2/min"):
            codes = [self.client.get(f"{self.base}/config/", HTTP_ORIGIN=SITE).status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])

    def test_one_key_limit_does_not_block_another_key(self):
        other = WidgetKeyService.create(self.host, {"name": "Other", "allowed_origins": [SITE]})
        with patch.object(WidgetReadThrottle, "rate", "1/min"):
            self.client.get(f"{self.base}/config/", HTTP_ORIGIN=SITE)
            self.assertEqual(self.client.get(f"{self.base}/config/", HTTP_ORIGIN=SITE).status_code, 429)
            self.assertEqual(
                self.client.get(f"/api/v1/widget/{other.key}/config/", HTTP_ORIGIN=SITE).status_code, 200
            )

    def _fake_booking(self):
        return object()
