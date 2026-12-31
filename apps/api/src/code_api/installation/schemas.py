"""The Settings page, as the API sends it (settings 1, S11; settings 2, P1)."""

from typing import Literal

from ninja import Schema

from code_api.steps import Step


class ChoiceOut(Schema):
    value: str
    label: str


class OptionOut(Schema):
    key: str
    label: str
    help: str
    kind: Literal["text", "pick", "secret"]
    choices: list[ChoiceOut]
    value: str | None  # null for a secret, always
    has_secret: bool  # a secret is kept


class GroupOut(Schema):
    key: str
    title: str
    help: str
    note: str | None
    locked: str | None  # the variable in `.env` that sets the whole group, which wins; else None
    tries: str | None  # its test's label
    options: list[OptionOut]


class InFilesOut(Schema):
    """What only a file can change, shown so that nobody looks for it in vain."""

    label: str
    value: str
    variable: str


class SettingsOut(Schema):
    groups: list[GroupOut]
    files: list[InFilesOut]
    steps: list[Step]  # what sets a site up, done and not


class GroupIn(Schema):
    """Every value of a group. A secret that is left out stays as it is."""

    values: dict[str, str | None]


class TriedOut(Schema):
    says: str
