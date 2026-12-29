"""Every prompt a call site sends, read by its id (AI kinds spec, A3): id `name@n` is the file
`ai/prompts/name.vn.txt`. The id is what `AICall.prompt_id` records, so it never changes; a new
version is a new file."""

import re
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from code_api.errors import DomainError

NAME = re.compile(r"[a-z][a-z-]*")


class NoSuchPrompt(DomainError):
    code, status = "CA0508", 422
    says = "This prompt version is unavailable."


@dataclass(frozen=True)
class Prompt:
    id: str
    text: str


@lru_cache(maxsize=32)  # a dozen prompts, each read once
def prompt(identity: str) -> Prompt:
    name, at, version = identity.partition("@")
    # A plain name only: an id never reaches outside the prompts' folder.
    if not at or not version.isdigit() or not NAME.fullmatch(name):
        raise NoSuchPrompt()
    try:
        text = files("code_api.ai.prompts").joinpath(f"{name}.v{version}.txt").read_text("utf-8")
    except OSError:
        raise NoSuchPrompt() from None
    return Prompt(identity, text)
