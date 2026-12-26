"""Whether the services Code depends on are reachable (M0 part 3). No other app uses it; its
worker task is found here."""

from code_api.health.heartbeat import heartbeat

__all__ = ["heartbeat"]
