"""Every closed list of words in the content format, once (one-representation spec, N1).

A list is a named type, so a field that holds one of its words says so in Python, in the API's
schema and in the web app's types; beside it, the same words as a tuple, for what lists them.
`Level` is in `levels.py`, as an enum, because levels are ordered.
"""

from typing import Literal, get_args

type AnswerKind = Literal["choice", "number", "sequence", "order", "figure"]
type BlockKind = Literal[
    "text", "try", "callout", "sequence", "math", "example", "image", "figure", "problem"
]
type CalloutKind = Literal["misconception", "caveat", "convention"]
type LinkKind = Literal["needs", "goes-deeper", "related"]
type ResourceKind = Literal["video", "reading", "tutorial", "exercise"]
type Display = Literal["embed", "link"]

ANSWER_KINDS: tuple[AnswerKind, ...] = get_args(AnswerKind.__value__)
BLOCK_KINDS: tuple[BlockKind, ...] = get_args(BlockKind.__value__)
CALLOUT_KINDS: tuple[CalloutKind, ...] = get_args(CalloutKind.__value__)
LINK_KINDS: tuple[LinkKind, ...] = get_args(LinkKind.__value__)
RESOURCE_KINDS: tuple[ResourceKind, ...] = get_args(ResourceKind.__value__)
DISPLAYS: tuple[Display, ...] = get_args(Display.__value__)
