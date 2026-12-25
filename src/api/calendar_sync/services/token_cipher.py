import base64
import hashlib

from cryptography.fernet import Fernet

from django.conf import settings


class TokenCipher:
    """Encrypts OAuth tokens before they are stored. The key is CALENDAR_TOKEN_KEY when set
    (a Fernet key), otherwise derived from SECRET_KEY."""

    @staticmethod
    def _fernet():
        key = getattr(settings, "CALENDAR_TOKEN_KEY", None)
        if not key:
            digest = hashlib.sha256(("calendar-token:" + settings.SECRET_KEY).encode()).digest()
            key = base64.urlsafe_b64encode(digest)
        return Fernet(key)

    @classmethod
    def encrypt(cls, value):
        return cls._fernet().encrypt(value.encode()).decode()

    @classmethod
    def decrypt(cls, value):
        return cls._fernet().decrypt(value.encode()).decode()
