"""Asking an address for the newest published package (self-hosting part 4, P6): once a day, and
again within the hour after a failure. What arrives whole is kept; the follower builds from what is
kept, so nothing here is needed for a rebuild."""

import logging
import time
from collections.abc import Iterator
from datetime import timedelta

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from code_api import site
from code_api.content import services as content
from code_api.notices import Notice

log = logging.getLogger(__name__)
MAX_PACKAGE = 200 * 1024 * 1024  # bytes
ASKED_KEY = "content:packages:asked"  # which address, how it went, and when to ask again
A_DAY, AN_HOUR = 24 * 3600, 3600
LONG = timedelta(days=2)  # a day between two askings, and a day of failures
BY_HAND = "files"  # the address when nothing is asked for newer ones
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
        content.asked()
    except Exception as error:
        log.warning("content packages: %s: %s", address, error)
        well = False
    again = time.time() + (A_DAY if well else AN_HOUR)
    cache.set(ASKED_KEY, {"address": address, "well": well, "again": again}, None)


def notices() -> Iterator[Notice]:
    """What a package site's operator should know of its content (self-hosting part 7, I8)."""
    if site.authoring():
        return
    live, newest = content.applied(), content.packages().first()
    shown = None if live is None else live.version
    if newest is not None and newest.version != shown and content.refused(newest.commit):
        readers = "Readers see no lessons."
        if live is not None:
            readers = "Readers see the lessons from before."
            if shown is not None:
                readers = f"Readers see content {shown}."
        yield Notice(
            says=f"Content {newest.version} needs a newer release of Comeni Code. {readers}"
        )
    if live is not None and not content.shows_a_package() and newest is None:
        yield Notice(
            says="The published lessons have not come yet. Readers see the ones from before."
        )
    given_by_hand = settings.CODE_CONTENT_PACKAGES == BY_HAND
    if newest is not None and not given_by_hand and timezone.now() - newest.asked_at > LONG:
        yield Notice(says=f"No newer content could be asked for since {newest.asked_at:%-d %B}.")
