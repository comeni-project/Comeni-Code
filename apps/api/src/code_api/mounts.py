"""How an app names its routes in its `AppConfig`; `api.py` mounts them (part 10 spec, A3.5)."""

from typing import NamedTuple


class Mount(NamedTuple):
    prefix: str
    router: str  # its dotted path, imported once every app is ready
    # Whether it is only for writing lessons, which a site that follows packages does not offer
    # (self-hosting part 4, P9). No default: each says.
    writing: bool
