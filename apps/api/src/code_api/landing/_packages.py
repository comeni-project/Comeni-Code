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
ASKED_KEY = "content:packages:next"  # when to ask again, in seconds; gone is now
A_DAY, AN_HOUR = 24 * 3600, 3600
TIMEOUT = (10, 60)  # seconds to connect, and between two chunks


def _fetch(address: str) -> None:
    """Keep what the address offers, if it is new; raise when it does not answer well."""
    newest = content.packages().first()
    known = "" if newest is None or newest.address != address else newest.etag
    headers = {"User-Agent": "Comeni-Code"} | ({"If-None-Match": known} if known else {})
    with requests.get(address, stream=True, timeout=TIMEOUT, headers=headers) as answer:
        if answer.status_code == 304:
            return
        answer.raise_for_status()
        data = bytearray()
        for chunk in answer.iter_content(chunk_size=1 << 16):
            data += chunk
            if len(data) > MAX_PACKAGE:
                raise ValueError(f"it is larger than {MAX_PACKAGE // 1_000_000} MB")
        kept = content.keep(bytes(data), address=address, etag=answer.headers.get("ETag", ""))
    if kept.problems:
        raise ValueError(str(kept.problems[0]))


def ask(address: str, *, now: bool = False) -> None:
    """Ask if it is time, or `now`. A failure is logged and waits its hour: what is kept stands."""
    if not now and (cache.get(ASKED_KEY) or 0) > time.time():
        return
    wait = A_DAY
    try:
        _fetch(address)
    except (requests.RequestException, ValueError) as error:
        log.warning("content packages: %s: %s", address, error)
        wait = AN_HOUR
    cache.set(ASKED_KEY, time.time() + wait, None)
