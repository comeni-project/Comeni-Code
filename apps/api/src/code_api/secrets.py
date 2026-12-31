"""Secrets a page keeps, sealed at rest (M5G.3; settings 1, S4). The key is `CODE_SETTINGS_KEY`;
without one it is made from the site's own secret key, so a page can always keep a secret. None is
ever sent back: a page reads only that one is set, and what tells it from another."""

import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings


class Hidden:
    """A secret that never prints, so a traceback or a log line cannot show it."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "Hidden(…)"

    __str__ = __repr__


def _fernet() -> Fernet:
    given: str | None = settings.CODE_SETTINGS_KEY
    if given is not None:
        return Fernet(given.encode())
    made = HKDF(SHA256(), length=32, salt=None, info=b"comeni-code settings")
    return Fernet(base64.urlsafe_b64encode(made.derive(settings.SECRET_KEY.encode())))


def seal(text: str) -> bytes:
    return _fernet().encrypt(text.encode())


def open_(sealed: bytes) -> str | None:
    """The secret, or None when it cannot be read: the key changed since (enter it again)."""
    try:
        return _fernet().decrypt(bytes(sealed)).decode()
    except InvalidToken:
        return None
