"""Versioned public AI receipts. Private drafting evidence never belongs in content files."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, fields, is_dataclass, replace
from typing import TYPE_CHECKING, Any

from code_schema.blocks import (
    Block,
    FigureBlock,
    ImageBlock,
    ProblemBlock,
    TextBlock,
    TryBlock,
)
from code_schema.files import PROVENANCE_FILE
from code_schema.problems import Problem
from code_schema.refs import ExamRef, FigureRef, ItemRef, NodeRef, ProblemRef, ResourceRef

if TYPE_CHECKING:
    from code_schema.node import Node

_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")


def canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _plain(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in fields(value) if f.compare}
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, tuple | list):
        return [_plain(v) for v in value]
    return value


VERSION = 1
Setting = int | float | str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Source:
    """A source a model was given, by its hash; what is public of it, when it is."""

    hash: str
    title: str | None = None
    url: str | None = None
    licence: str | None = None


@dataclass(frozen=True, slots=True)
class Receipt:
    """Which model wrote an item, by which prompt and settings, from which sources."""

    model: str
    prompt_id: str
    # A mapping, not fields: an absent setting and a null one are written differently.
    settings: Mapping[str, Setting]
    sources: tuple[Source, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Binding:
    """An item's receipts, bound to the item as it is by its fingerprint."""

    fingerprint: str
    receipts: tuple[str, ...]
    baseline: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Provenance:
    """What provenance.json holds: public receipts, and the items each is bound to. Items are keyed
    by the ref as written (`block/3`), as the file and the API hold them."""

    receipts: Mapping[str, Receipt]
    items: Mapping[str, Binding]
    version: int = VERSION

    def binding(self, ref: ItemRef) -> Binding | None:
        return self.items.get(str(ref))

    @staticmethod
    def of(value: Mapping[str, Any]) -> Provenance:
        """The classes from the file's JSON, already checked by `read_provenance`'s rules."""
        return Provenance(
            receipts={
                identity: Receipt(
                    receipt["model"],
                    receipt["prompt_id"],
                    dict(receipt["settings"]),
                    tuple(Source(**source) for source in receipt["sources"]),
                )
                for identity, receipt in value["receipts"].items()
            },
            items={
                key: Binding(
                    fingerprint=binding["fingerprint"],
                    receipts=tuple(binding["receipts"]),
                    baseline=binding.get("baseline"),
                )
                for key, binding in value["items"].items()
            },
        )

    def json(self) -> dict[str, Any]:
        """As the file writes it: a source's absent fields left out."""
        return {
            "version": self.version,
            "receipts": {
                identity: {
                    "model": r.model,
                    "prompt_id": r.prompt_id,
                    "settings": dict(r.settings),
                    "sources": [
                        {k: v for k, v in _plain(source).items() if v is not None}
                        for source in r.sources
                    ],
                }
                for identity, r in self.receipts.items()
            },
            "items": {
                key: {
                    "fingerprint": b.fingerprint,
                    "receipts": list(b.receipts),
                    "baseline": b.baseline,
                }
                for key, b in self.items.items()
            },
        }


def items(node: Node) -> dict[ItemRef, Any]:
    """Canonical content identities, shared by validation and explicit Studio origin transforms.

    File identities supplement Review's placed keys: a shared figure is still one editable file.
    Each placed question/block includes the files it reads, so changing data changes its receipt.
    """
    figures = {f.stem: f.text for f in node.figures}
    questions = {q.id: q for q in node.questions}
    result: dict[ItemRef, Any] = {
        NodeRef(): {
            k: _plain(getattr(node, k))
            for k in (
                "title",
                "claim",
                "region",
                "level",
                "minutes",
                "needs",
                "goes_deeper",
                "related",
            )
        }
    }

    def shown(content: object, stems: Iterable[str]) -> dict[str, Any]:
        return {
            "content": _plain(content),
            "figures": {stem: figures[stem] for stem in stems if stem in figures},
        }

    for at, block in enumerate(node.blocks):
        held = questions[block.question] if isinstance(block, TryBlock) else block
        result[block.key(at)] = shown(held, held.figures)
    result.update({ResourceRef(at): _plain(r) for at, r in enumerate(node.resources)})
    for asked in node.exam:
        result[ExamRef(asked.id)] = shown(asked, asked.figures)
    result.update({FigureRef(stem): text for stem, text in figures.items()})
    if node.problem is not None:
        result[ProblemRef()] = node.problem.text
    return result


def fingerprints(node: Node) -> dict[ItemRef, str]:
    return {key: digest(value) for key, value in items(node).items()}


Labels = list[tuple[Block, list[ItemRef]]]
"""A node's blocks after an edit, each with the refs it had before; a new block has none."""


def labels_of(node: Node) -> Labels:
    return [(block, [block.key(at)]) for at, block in enumerate(node.blocks)]


def carry_origins(
    before: Node,
    after: Node,
    labels: Labels,
    renamed: Mapping[ItemRef, ItemRef] | None = None,
) -> Node:
    """`after`, its receipts carried from `before` by `labels`: how the edit moved each block.
    Adjacent texts merge as the body reads them, keeping both labels; a resource follows its URL; an
    exam question follows `renamed`; any other item keeps its ref. Not a content-similarity match:
    identical blocks keep their own labels."""
    if before.provenance is None:
        return after
    groups: Labels = []
    for block, held in labels:
        if groups and isinstance(block, TextBlock) and isinstance(groups[-1][0], TextBlock):
            groups[-1][1].extend(held)
        else:
            groups.append((block, list(held)))
    assert len(groups) == len(after.blocks), "an edit's labels must follow its blocks"
    mapping: dict[ItemRef, list[ItemRef]] = {
        block.key(at): held
        for at, (block, (_, held)) in enumerate(zip(after.blocks, groups, strict=True))
    }
    for at, resource in enumerate(after.resources):
        mapping[ResourceRef(at)] = [
            ResourceRef(i) for i, r in enumerate(before.resources) if r.url == resource.url
        ]
    for new, old in (renamed or {}).items():
        mapping[new] = [old]
    return _bound(before.provenance, after, mapping)


def _bound(public: Provenance, node: Node, mapping: Mapping[ItemRef, list[ItemRef]]) -> Node:
    """Each item of `node` bound to the receipts its labels held, by its fingerprint now."""
    current = items(node)
    old = public.items
    bound: dict[str, Binding] = {}
    for ref, value in current.items():
        labels = [str(label) for label in mapping.get(ref, [ref])]
        ids = list(
            dict.fromkeys(i for label in labels if label in old for i in old[label].receipts)
        )
        baselines = {
            old[label].baseline
            if old[label].baseline is not None or len(old[label].receipts) != 1
            else old[label].receipts[0]
            for label in labels
            if label in old
        }
        # A shared file's origin is shown at every placement, including a question's figure.
        if isinstance(value, dict):
            for stem in value.get("figures", {}):
                held = old.get(str(FigureRef(stem)))
                ids += [i for i in (held.receipts if held else ()) if i not in ids]
        if ids:
            bound[str(ref)] = Binding(
                fingerprint=digest(value),
                receipts=tuple(ids),
                baseline=next(iter(baselines)) if len(baselines) == 1 else None,
            )
    used = {i for binding in bound.values() for i in binding.receipts}
    result = Provenance(
        receipts={i: r for i, r in public.receipts.items() if i in used}, items=bound
    )
    return replace(node, provenance=result if bound else None, origin_mapped=True)


def remap(
    before: Node, after: Node, operation: str, args: tuple[Any, ...], kwargs: dict[str, Any]
) -> Node:
    """Transform origin labels with the operation (until part 7 makes each edit a class)."""
    if before.provenance is None:
        return after
    tagged = labels_of(before)

    def argument(index: int, name: str) -> Any:
        return args[index] if index < len(args) else kwargs.get(name)

    if operation == "insert_block":
        tagged.insert(argument(0, "at"), (argument(1, "block"), []))
    elif operation == "delete_block":
        tagged.pop(argument(0, "at"))
    elif operation == "update_block":
        at = argument(0, "at")
        tagged[at] = (argument(1, "block"), tagged[at][1])
    elif operation == "move_block":
        tagged.insert(argument(1, "to"), tagged.pop(argument(0, "at")))
    elif operation in ("remove_image", "remove_figure", "remove_problem"):
        cls = {
            "remove_image": ImageBlock,
            "remove_figure": FigureBlock,
            "remove_problem": ProblemBlock,
        }[operation]
        tagged = [
            (b, ids)
            for b, ids in tagged
            if not (
                isinstance(b, cls)
                and (
                    operation == "remove_problem"
                    or getattr(b, "file", None)
                    == argument(0, "file" if operation == "remove_image" else "stem")
                )
            )
        ]
    elif operation == "add_figure" and kwargs.get("question") is None:
        at = argument(0, "at")
        tagged.insert(at, (after.blocks[at], []))
    elif operation == "set_problem" and before.problem is None:
        tagged.append((after.blocks[-1], []))
    renamed: dict[ItemRef, ItemRef] = {}
    if operation == "update_exam_question":
        renamed = {ExamRef(argument(1, "question").id): ExamRef(argument(0, "question_id"))}
    return carry_origins(before, after, tagged, renamed)


def attach(node: Node, ref: ItemRef, identity: str, receipt: Receipt) -> Node:
    """Attach a validated public receipt after a deliberate author acceptance."""
    public = node.provenance or Provenance(receipts={}, items={})
    key = str(ref)
    held = public.items.get(key)
    with_receipt = Provenance(
        receipts={**public.receipts, identity: receipt},
        items={
            **public.items,
            key: Binding(
                fingerprint="",
                receipts=tuple(dict.fromkeys([*(held.receipts if held else ()), identity])),
                baseline=identity,
            ),
        },
    )
    return _bound(with_receipt, node, {})


def tracked(function: Callable[..., Node]) -> Callable[..., Node]:
    def applied(node: Node, *args: Any, **kwargs: Any) -> Node:
        result = function(node, *args, **kwargs)
        return remap(node, result, function.__name__, args, kwargs)

    applied.__name__ = function.__name__
    applied.__doc__ = function.__doc__
    return applied


def write_provenance(provenance: Provenance) -> str:
    return (
        json.dumps(provenance.json(), sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)
        + "\n"
    )


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value


def _nonfinite(value: str) -> None:
    raise ValueError("non-finite JSON number")


def _closed(value: Any, required: set[str], optional: set[str] | None = None) -> None:
    if not isinstance(value, dict) or not required <= value.keys() <= required | (
        optional or set()
    ):
        raise ValueError("unknown or missing public provenance fields")


def read_provenance(
    text: str | None, node: Node, *, file: str = PROVENANCE_FILE
) -> tuple[Provenance | None, list[Problem]]:
    if text is None:
        return None, []
    try:
        value = json.loads(text, object_pairs_hook=_object, parse_constant=_nonfinite)
        canonical(value)
    except ValueError, RecursionError:
        return None, [
            Problem(file=file, code="CS1200", message="provenance must be unambiguous JSON")
        ]
    code = "CS1201"
    try:
        _closed(value, {"version", "receipts", "items"})
        if type(value["version"]) is not int or value["version"] != 1:
            raise ValueError("unsupported provenance version")
        if not isinstance(value["receipts"], dict) or not isinstance(value["items"], dict):
            raise ValueError("receipts and items must be mappings")
        for identity, receipt in value["receipts"].items():
            if not _UUID.fullmatch(identity):
                raise ValueError("a public receipt needs a UUID")
            _closed(receipt, {"model", "prompt_id", "settings", "sources"})
            if not all(isinstance(receipt[k], str) and receipt[k] for k in ("model", "prompt_id")):
                raise ValueError("receipt model and prompt id are required")
            _closed(receipt["settings"], set(), {"temperature", "reasoning_effort", "timeout"})
            settings = receipt["settings"]
            if "timeout" in settings and (
                type(settings["timeout"]) is not int or settings["timeout"] <= 0
            ):
                raise ValueError("invalid timeout")
            if (
                "temperature" in settings
                and settings["temperature"] is not None
                and type(settings["temperature"]) not in (int, float)
            ):
                raise ValueError("invalid temperature")
            if "reasoning_effort" in settings and not isinstance(settings["reasoning_effort"], str):
                raise ValueError("invalid reasoning effort")
            if not isinstance(receipt["sources"], list):
                raise ValueError("sources must be a list")
            for source in receipt["sources"]:
                _closed(source, {"hash"}, {"title", "url", "licence"})
                if not isinstance(source["hash"], str) or not _HASH.fullmatch(source["hash"]):
                    code = "CS1203"
                    raise ValueError("invalid source hash")
                if not all(isinstance(v, str) for v in source.values()):
                    raise ValueError("invalid public source reference")
        actual = {str(ref): value for ref, value in fingerprints(node).items()}
        for key, binding in value["items"].items():
            _closed(binding, {"fingerprint", "receipts"}, {"baseline"})
            code = "CS1202"
            if key not in actual or binding["fingerprint"] != actual[key]:
                raise ValueError("provenance does not match its content item")
            code = "CS1203"
            ids = binding["receipts"]
            if binding.get("baseline") is not None and binding["baseline"] not in ids:
                raise ValueError("unknown baseline receipt")
            if (
                not isinstance(ids, list)
                or not ids
                or not all(isinstance(i, str) and i in value["receipts"] for i in ids)
                or len(ids) != len(set(ids))
            ):
                raise ValueError("unknown or repeated receipt reference")
        return Provenance.of(value), []
    except (ValueError, TypeError, KeyError, RecursionError) as error:
        return None, [Problem(file=file, code=code, message=str(error))]
