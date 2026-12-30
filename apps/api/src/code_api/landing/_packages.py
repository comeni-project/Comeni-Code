"""Asking an address for the newest published package (self-hosting part 4, P6): once a day, and
again within the hour after a failure. What arrives whole is kept; the follower builds from what is
kept, so nothing here is needed for a rebuild."""

import logging
import time

import requests
from django.core.cache import cache

from code_api.content import services as content

log = logging.getLogger(__name__)
MAX_PACKAGE = 200 * 1024 * 1024  # bytes
ASKED_KEY = "content:packages:asked"  # which address, how it went, and when to ask again
A_DAY, AN_HOUR = 24 * 3600, 3600
TIMEOUT = (10, 60)  # seconds to connect, and between two answers
WHOLE = 15 * 60  # seconds for all of it: other rounds wait meanwhile


def _fetch(address: str) -> None:
    """Keep what the address offers, if it is new; raise when it does not answer well."""
    newest = content.packages().first()
    known = "" if newest is None or newest.address != address else newest.etag
    headers = {"User-Agent": "Comeni-Code", "Accept-Encoding": "identity"} | (
        {"If-None-Match": known} if known else {}
    )
    with requests.get(address, stream=True, timeout=TIMEOUT, headers=headers) as answer:
        if answer.status_code == 304:
            return
        answer.raise_for_status()
        data, started = bytearray(), time.monotonic()
        # As it is sent: some servers call a .tar.gz an encoding, and it would arrive unpacked.
        while chunk := answer.raw.read1(1 << 16, decode_content=False):
            data += chunk
            if time.monotonic() - started > WHOLE:
                raise ValueError(f"it took more than {WHOLE // 60} minutes")
            if len(data) > MAX_PACKAGE:
                raise ValueError(f"it is larger than {MAX_PACKAGE // 1_000_000} MB")
        kept = content.keep(bytes(data), address=address, etag=answer.headers.get("ETag", ""))
    if kept.problems:
        raise ValueError(str(kept.problems[0]))


def _due(address: str) -> bool:
    asked = cache.get(ASKED_KEY)
    if asked is None or asked["address"] != address or asked["again"] <= time.time():
        return True
    return bool(asked["well"]) and not content.packages().exists()  # the database was made again


def ask(address: str, *, now: bool = False) -> None:
    """Ask if it is time, or `now`. Whatever goes wrong is logged and waits its hour: what is kept
    stands, and the round goes on."""
    if not now and not _due(address):
        return
    well = True
    try:
        _fetch(address)
    except Exception as error:
        log.warning("content packages: %s: %s", address, error)
        well = False
    again = time.time() + (A_DAY if well else AN_HOUR)
    cache.set(ASKED_KEY, {"address": address, "well": well, "again": again}, None)
