"""The api container's health check: is the server answering? (M0 part 8 spec, P8.3)

200 and 503 both count. A 503 means a check is down, which the health page reports; the API
itself is serving, and a stopped worker must not make Docker call the API unhealthy.
Run as `python -m code_api.health.probe`.
"""

import http.client
import sys
from urllib.parse import urlsplit

URL = "http://127.0.0.1:8000/api/health"
SERVING = {200, 503}


def status(url: str = URL, timeout: float = 5) -> int | None:
    """The HTTP status the URL answers with, or None if nothing answers. `http.client` asks the
    address itself: `urllib` would go through an outbound proxy set for the container (H6)."""
    parts = urlsplit(url)
    connection = http.client.HTTPConnection(parts.netloc, timeout=timeout)
    try:
        connection.request("GET", parts.path)
        return connection.getresponse().status
    except OSError, http.client.HTTPException:  # refused, timed out, or not HTTP
        return None
    finally:
        connection.close()


def main(url: str = URL, *, whole: bool = False) -> int:
    """`whole`: nothing may be down, as before an upgrade is confirmed (self-hosting part 9, U3)."""
    return 0 if status(url) in ({200} if whole else SERVING) else 1


if __name__ == "__main__":
    sys.exit(main(whole="--whole" in sys.argv))
