"""The grouping key of a request's title, v2 (decisions spec D3).

Kept free of models so a migration can recompute stored keys with it. A change to what counts as
the same title is a new version, recomputed by its own migration.
"""

import hashlib
import re
import unicodedata

_APOSTROPHES = re.compile(r"['’ʼ`´]")
_SEPARATORS = re.compile(r"[\W_]+")


def key(title: str) -> str:
    """Titles that differ only in case, accents, apostrophes, punctuation or spacing share a key."""
    text = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", title).casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = _SEPARATORS.sub(" ", _APOSTROPHES.sub("", text)).strip()
    return hashlib.sha256(f"v2:{text}".encode()).hexdigest()
