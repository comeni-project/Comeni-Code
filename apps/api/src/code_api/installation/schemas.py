"""The Settings page, as the API sends it (settings 1, S11)."""

from ninja import Schema


class OptionOut(Schema):
    key: str
    label: str
    help: str
    value: str | None
    locked: str | None  # the variable in `.env` that sets it, which wins; else None


class InFilesOut(Schema):
    """What only a file can change, shown so that nobody looks for it in vain."""

    label: str
    value: str
    variable: str


class SettingsOut(Schema):
    options: list[OptionOut]
    files: list[InFilesOut]


class OptionIn(Schema):
    value: str  # empty: none
