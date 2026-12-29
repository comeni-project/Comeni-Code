"""What a call site resolves to: a route to a model, or why there is none (M5G.3, M5G.5). Below
the connections and the gateway, which both speak in them."""

from dataclasses import dataclass

from code_api.ai import secrets

CHATGPT_PREFIX = "chatgpt/"
ENV_NAME = "From .env"


@dataclass(frozen=True)
class Refused:
    code: str  # CA04xx
    sentence: str
    call_id: int | None = None


@dataclass(frozen=True)
class Route:
    connection_name: str
    kind: str  # chatgpt, self-hosted, hosted, or env
    model: str
    api_key: secrets.Hidden | None
    api_base: str | None
    temperature: float | None = None
    reasoning_effort: str = ""
    timeout: int | None = None


NO_MODEL = Refused("CA0400", "No model: add a connection on the AI page.")
