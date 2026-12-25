from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.core import signing
from django.utils import timezone

from calendar_sync.enums import CalendarProvider
from calendar_sync.exceptions import (
    GoogleNotConfiguredError,
    GoogleOAuthError,
    InvalidOAuthStateError,
)
from calendar_sync.models import CalendarConnection
from calendar_sync.services.token_cipher import TokenCipher
from django.conf import settings


class GoogleOAuthService:
    """Connect and disconnect a user's Google Calendar (OAuth 2.0 authorization code flow).
    The frontend sends the person to Google, Google sends them back to the frontend with a
    code, and the frontend hands the code to us."""

    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
    REVOKE_URL = "https://oauth2.googleapis.com/revoke"
    SCOPES = [
        "openid",
        "email",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.freebusy",
    ]
    STATE_SALT = "calendar_sync.google.state"
    STATE_MAX_AGE_SECONDS = 600
    TIMEOUT = 10

    @classmethod
    def _config(cls):
        client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", None)
        secret = getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", None)
        redirect = getattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", None)
        if not (client_id and secret and redirect):
            raise GoogleNotConfiguredError()
        return client_id, secret, redirect

    @classmethod
    def get_connection(cls, user):
        return CalendarConnection.objects.filter(user=user, provider=CalendarProvider.GOOGLE).first()

    @classmethod
    def authorization_url(cls, user):
        client_id, _secret, redirect = cls._config()
        state = signing.dumps({"user": user.pk}, salt=cls.STATE_SALT)
        query = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect,
                "response_type": "code",
                "scope": " ".join(cls.SCOPES),
                # offline + consent make Google issue a refresh token every time
                "access_type": "offline",
                "prompt": "consent",
                "state": state,
            }
        )
        return f"{cls.AUTH_URL}?{query}"

    @classmethod
    def _check_state(cls, user, state):
        try:
            data = signing.loads(state, salt=cls.STATE_SALT, max_age=cls.STATE_MAX_AGE_SECONDS)
        except signing.BadSignature:
            raise InvalidOAuthStateError()
        if data.get("user") != user.pk:
            raise InvalidOAuthStateError()

    @classmethod
    def connect(cls, user, code, state):
        cls._check_state(user, state)
        client_id, secret, redirect = cls._config()
        try:
            token_response = requests.post(
                cls.TOKEN_URL,
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": secret,
                    "redirect_uri": redirect,
                    "grant_type": "authorization_code",
                },
                timeout=cls.TIMEOUT,
            )
            if token_response.status_code != 200:
                raise GoogleOAuthError()
            tokens = token_response.json()
            access_token = tokens["access_token"]
            info_response = requests.get(
                cls.USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=cls.TIMEOUT,
            )
            if info_response.status_code != 200:
                raise GoogleOAuthError()
            email = info_response.json()["email"]
        except (requests.RequestException, KeyError, ValueError):
            raise GoogleOAuthError()

        existing = cls.get_connection(user)
        refresh_token = tokens.get("refresh_token")
        if not refresh_token and existing and existing.encrypted_refresh_token:
            # Google only sends a refresh token on the first consent; keep the one we have
            encrypted_refresh = existing.encrypted_refresh_token
        else:
            encrypted_refresh = TokenCipher.encrypt(refresh_token) if refresh_token else ""

        connection, _ = CalendarConnection.objects.update_or_create(
            user=user,
            provider=CalendarProvider.GOOGLE,
            defaults={
                "account_email": email,
                "encrypted_access_token": TokenCipher.encrypt(access_token),
                "encrypted_refresh_token": encrypted_refresh,
                "access_token_expires_at": timezone.now()
                + timedelta(seconds=int(tokens.get("expires_in", 3600))),
                "scopes": tokens.get("scope", ""),
            },
        )
        return connection

    @classmethod
    def disconnect(cls, user):
        """Forget the connection. Returns False when there was none. Telling Google to revoke
        the token is best effort: the person is disconnected here even if Google is down."""
        connection = cls.get_connection(user)
        if connection is None:
            return False
        token = connection.encrypted_refresh_token or connection.encrypted_access_token
        try:
            requests.post(
                cls.REVOKE_URL,
                data={"token": TokenCipher.decrypt(token)},
                timeout=cls.TIMEOUT,
            )
        except Exception:
            pass
        connection.delete()
        return True
