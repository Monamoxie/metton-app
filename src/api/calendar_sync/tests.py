from datetime import timedelta
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from calendar_sync.models import CalendarConnection
from calendar_sync.services import GoogleOAuthService, TokenCipher
from identity.models.user import User

GOOGLE = {
    "GOOGLE_OAUTH_CLIENT_ID": "client-id",
    "GOOGLE_OAUTH_CLIENT_SECRET": "client-secret",
    "GOOGLE_OAUTH_REDIRECT_URI": "http://localhost:4000/callback",
}


def fake_response(status_code=200, body=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = body or {}
    return response


def google_answers(refresh_token="refresh-1"):
    """Stand in for Google's token and userinfo endpoints."""
    tokens = {"access_token": "access-1", "expires_in": 3600, "scope": "openid email"}
    if refresh_token:
        tokens["refresh_token"] = refresh_token
    return patch.multiple(
        "calendar_sync.services.google_oauth_service.requests",
        post=MagicMock(return_value=fake_response(200, tokens)),
        get=MagicMock(return_value=fake_response(200, {"email": "me@gmail.com"})),
    )


@override_settings(**GOOGLE)
class GoogleConnectTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="host@example.com", password="password123")
        self.client.force_authenticate(self.user)

    def state(self):
        url = self.client.get("/api/v1/calendar-sync/google/authorize/").json()["data"]["authorization_url"]
        return parse_qs(urlparse(url).query)["state"][0]

    def test_authorize_returns_the_google_consent_address(self):
        response = self.client.get("/api/v1/calendar-sync/google/authorize/")
        url = response.json()["data"]["authorization_url"]
        query = parse_qs(urlparse(url).query)
        self.assertTrue(url.startswith("https://accounts.google.com/"))
        self.assertEqual(query["client_id"], ["client-id"])
        self.assertEqual(query["access_type"], ["offline"])
        self.assertIn("state", query)

    @override_settings(GOOGLE_OAUTH_CLIENT_ID=None)
    def test_authorize_says_so_when_google_is_not_set_up(self):
        response = self.client.get("/api/v1/calendar-sync/google/authorize/")
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_callback_stores_the_connection_with_encrypted_tokens(self):
        state = self.state()
        with google_answers():
            response = self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "abc", "state": state}, format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        connection = CalendarConnection.objects.get(user=self.user)
        self.assertEqual(connection.account_email, "me@gmail.com")
        self.assertNotIn("access-1", connection.encrypted_access_token)
        self.assertEqual(TokenCipher.decrypt(connection.encrypted_refresh_token), "refresh-1")
        self.assertGreater(connection.access_token_expires_at, timezone.now() + timedelta(minutes=50))

    def test_reconnecting_keeps_the_old_refresh_token_when_google_sends_none(self):
        with google_answers("refresh-1"):
            self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "a", "state": self.state()}, format="json"
            )
        with google_answers(None):
            self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "b", "state": self.state()}, format="json"
            )
        self.assertEqual(CalendarConnection.objects.filter(user=self.user).count(), 1)
        connection = CalendarConnection.objects.get(user=self.user)
        self.assertEqual(TokenCipher.decrypt(connection.encrypted_refresh_token), "refresh-1")

    def test_callback_rejects_a_forged_state(self):
        with google_answers():
            response = self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "abc", "state": "forged"}, format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(CalendarConnection.objects.exists())

    def test_callback_rejects_a_state_made_for_another_user(self):
        state = self.state()
        self.client.force_authenticate(User.objects.create_user(email="other@example.com", password="password123"))
        with google_answers():
            response = self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "abc", "state": state}, format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(CalendarConnection.objects.exists())

    def test_callback_reports_a_refusal_from_google(self):
        state = self.state()
        refusal = patch(
            "calendar_sync.services.google_oauth_service.requests.post",
            return_value=fake_response(400, {"error": "invalid_grant"}),
        )
        with refusal:
            response = self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "bad", "state": state}, format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertFalse(CalendarConnection.objects.exists())

    def test_status_shows_connected_account_then_disconnect_removes_it(self):
        self.assertFalse(self.client.get("/api/v1/calendar-sync/google/").json()["data"]["connected"])
        with google_answers():
            self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "a", "state": self.state()}, format="json"
            )
        data = self.client.get("/api/v1/calendar-sync/google/").json()["data"]
        self.assertTrue(data["connected"])
        self.assertEqual(data["account_email"], "me@gmail.com")
        with patch("calendar_sync.services.google_oauth_service.requests.post") as revoke:
            response = self.client.delete("/api/v1/calendar-sync/google/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(revoke.call_args.kwargs["data"], {"token": "refresh-1"})
        self.assertFalse(CalendarConnection.objects.exists())

    def test_disconnect_still_works_when_google_cannot_be_reached(self):
        with google_answers():
            self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "a", "state": self.state()}, format="json"
            )
        with patch("calendar_sync.services.google_oauth_service.requests.post", side_effect=OSError):
            response = self.client.delete("/api/v1/calendar-sync/google/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(CalendarConnection.objects.exists())

    def test_disconnect_with_no_connection_is_not_found(self):
        self.assertEqual(self.client.delete("/api/v1/calendar-sync/google/").status_code, status.HTTP_404_NOT_FOUND)

    def test_connections_are_private_to_each_user(self):
        with google_answers():
            self.client.post(
                "/api/v1/calendar-sync/google/callback/", {"code": "a", "state": self.state()}, format="json"
            )
        self.client.force_authenticate(User.objects.create_user(email="other@example.com", password="password123"))
        self.assertFalse(self.client.get("/api/v1/calendar-sync/google/").json()["data"]["connected"])

    def test_signed_out_visitors_are_turned_away(self):
        self.client.force_authenticate(None)
        for method, path in [("get", ""), ("get", "authorize/"), ("post", "callback/"), ("delete", "")]:
            response = getattr(self.client, method)(f"/api/v1/calendar-sync/google/{path}")
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class TokenCipherTests(APITestCase):
    def test_round_trip_and_not_plain_text(self):
        encrypted = TokenCipher.encrypt("secret-token")
        self.assertNotIn("secret-token", encrypted)
        self.assertEqual(TokenCipher.decrypt(encrypted), "secret-token")
