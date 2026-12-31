"""A connection kind is a class (AI kinds spec, A2): how a connection and a model make a route, what
its endpoint keeps, what a Test lists and tries, what a site's model must be on it, and what it
says of itself. Registered as defined; every other module asks `ConnectionKind.of`."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Any, ClassVar

import httpx

from code_api import secrets
from code_api.ai import chatgpt
from code_api.ai.models import Connection
from code_api.ai.routes import CHATGPT_PREFIX, Refused, Route

TEST_TIMEOUT = 20  # a Test's bound, on listing and on its one call (#462)
PROVIDER_MODEL = re.compile(r"^[a-z0-9_-]+/.+$")


class ConnectionKind(ABC):
    KINDS: ClassVar[dict[str, ConnectionKind]] = {}
    name: ClassVar[str]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        ConnectionKind.KINDS[cls.name] = cls()

    @staticmethod
    def of(connection: Connection) -> ConnectionKind:
        return ConnectionKind.KINDS[connection.kind]

    @abstractmethod
    def route(self, connection: Connection, model: str) -> Route | Refused:
        """The connection and a model as a route, or why they cannot be one."""

    def endpoint(self, given: str) -> str:
        """The endpoint it keeps of what was typed; most keep none."""
        return ""

    def status(self, connection: Connection) -> str | None:
        """What it says of itself before any Test's outcome; None for nothing."""
        return None

    def listed(self, connection: Connection) -> None:
        """What a Test lists, kept on the connection; most list nothing."""
        return

    def fallback(self) -> str:
        """The model a Test tries when it lists none and no site chose one."""
        return ""

    def tested(self, connection: Connection, model: str) -> None:
        """What an answered Test keeps of the model it tried."""
        return

    def refusal(self, connection: Connection, model: str) -> Refused | str | None:
        """Why a site may not choose `model` on it: a gateway refusal, or the name of the shape a
        model's name must have; None when it may."""
        return None


class Hosted(ConnectionKind):
    """A hosted provider, reached with the key the operator entered (sealed)."""

    name = "hosted"

    def route(self, connection: Connection, model: str) -> Route | Refused:
        if connection.key_sealed is None:
            return Refused("CA0400", f"{connection.name} has no key: enter one on the AI page.")
        key = secrets.open_(bytes(connection.key_sealed))
        if key is None:
            return Refused("CA0402", f"{connection.name}'s key cannot be read: enter it again.")
        return Route(connection.name, "hosted", model, secrets.Hidden(key), None)

    def refusal(self, connection: Connection, model: str) -> Refused | str | None:
        return None if PROVIDER_MODEL.match(model) else "provider/model"


class SelfHosted(ConnectionKind):
    """An OpenAI-compatible server the operator runs (Ollama, vLLM), listing its own models."""

    name = "self-hosted"

    def route(self, connection: Connection, model: str) -> Route | Refused:
        return Route(connection.name, "self-hosted", model, None, connection.endpoint or None)

    def endpoint(self, given: str) -> str:
        """An OpenAI-compatible base ends in /v1, where LiteLLM's openai/ provider asks."""
        given = given.strip().rstrip("/")
        return given if given.endswith("/v1") else f"{given}/v1"

    def listed(self, connection: Connection) -> None:
        connection.models_listed = [f"openai/{m}" for m in listed_models(connection.endpoint)]


class ChatGPT(ConnectionKind):
    """The ChatGPT plan, signed in once per installation; it answers only its own models."""

    name = "chatgpt"

    def route(self, connection: Connection, model: str) -> Route | Refused:
        if not model.startswith(CHATGPT_PREFIX):
            # Any other provider would be sent with no key, and LiteLLM fills one from the host.
            return Refused("CA0401", f"The ChatGPT plan answers only {CHATGPT_PREFIX}… models.")
        return Route(connection.name, "chatgpt", model, None, None)

    def status(self, connection: Connection) -> str | None:
        return "ran out" if connection.ran_out else None

    def fallback(self) -> str:
        return chatgpt.MODEL

    def tested(self, connection: Connection, model: str) -> None:
        if not connection.models_listed:
            connection.models_listed = [model]

    def refusal(self, connection: Connection, model: str) -> Refused | str | None:
        refused = self.route(connection, model)
        return refused if isinstance(refused, Refused) else None


def listed_models(endpoint: str) -> list[str]:
    """The model ids a self-hosted server lists at /v1/models (Ollama, vLLM)."""
    answer = httpx.get(f"{endpoint}/models", timeout=TEST_TIMEOUT)
    answer.raise_for_status()
    return sorted(str(item["id"]) for item in answer.json().get("data", []))


def ready(route: Route) -> Refused | None:
    """What must hold before a call goes: the plan's token fresh, owned by the gateway, so LiteLLM
    never signs in inside a call (M5G.4)."""
    if route.model.startswith(CHATGPT_PREFIX):
        token = chatgpt.fresh_token()
        if isinstance(token, Refused):
            return token
    return None
