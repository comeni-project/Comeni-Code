"""A skeleton's need targets and score keys (part 7 spec, E2), cut and joined only here.

A proposed stub needs an indexed node (`node/tpm`) or another stub of the same outline (`stub/s1`).
The judge scores each stub (`stub/s1`) and each need (`need/s1/node/tpm`). These name parts of a
proposal, not items of a node, so they are not `ItemRef`s.
"""

import re
from dataclasses import dataclass

_ID = re.compile(r"[^/\s]+")


@dataclass(frozen=True)
class NodeTarget:
    id: str

    def __str__(self) -> str:
        return f"node/{self.id}"


@dataclass(frozen=True)
class StubTarget:
    id: str

    def __str__(self) -> str:
        return f"stub/{self.id}"


NeedTarget = NodeTarget | StubTarget


def need_target(text: str) -> NeedTarget:
    kind, _, name = text.partition("/")
    if not _ID.fullmatch(name):
        raise ValueError(f"{text!r} names no node or stub")
    if kind == "node":
        return NodeTarget(name)
    if kind == "stub":
        return StubTarget(name)
    raise ValueError(f"{text!r} names no node or stub")


@dataclass(frozen=True)
class StubKey:
    stub: str

    def __str__(self) -> str:
        return f"stub/{self.stub}"


@dataclass(frozen=True)
class NeedKey:
    stub: str
    target: NeedTarget

    def __str__(self) -> str:
        return f"need/{self.stub}/{self.target}"


ScoreKey = StubKey | NeedKey


def score_key(text: str) -> ScoreKey:
    kind, _, rest = text.partition("/")
    if kind == "stub" and _ID.fullmatch(rest):
        return StubKey(rest)
    stub, _, target = rest.partition("/")
    if kind == "need" and _ID.fullmatch(stub):
        try:
            return NeedKey(stub, need_target(target))
        except ValueError:
            pass
    raise ValueError(f"{text!r} is not a stub's or a need's score key")
