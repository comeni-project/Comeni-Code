"""Only the captured target, schema and supplied sources can enter a drafting call."""

import pytest
from places import SALMON

from code_api.ai.services import NoSuchPrompt
from code_api.assist._context import build_messages
from code_api.assist._edits import candidate_edit, payload
from code_api.assist._refusals import DraftingError
from code_schema import Level, Node, blocks_of

NODE = Node(
    id="test",
    title="Test",
    claim="Count windows.",
    region="biology",
    level=Level.FOUNDATIONS,
    minutes=5,
    blocks=blocks_of("Two windows.\n"),
)


def test_block_adapter_refuses_an_operation_or_kind_change() -> None:
    assert payload(NODE, "block/0") == {"kind": "text", "markdown": "Two windows.\n"}
    with pytest.raises(DraftingError):
        candidate_edit(NODE, "block/0", {"kind": "image", "file": "secret.png"})
    with pytest.raises(DraftingError):
        candidate_edit(NODE, "block/0", {"kind": "text", "markdown": "ok", "publish": True})


def test_messages_contain_only_selected_context_and_a_versioned_prompt() -> None:
    messages = build_messages(
        "draft-block@1", NODE, "block/0", "Explain.", [], [], payload(NODE, "block/0")
    )
    assert "Count windows." in messages[1]["content"]
    assert "Two windows." in messages[1]["content"]
    assert "propose" in messages[0]["content"].lower()
    with pytest.raises(NoSuchPrompt) as missing:
        build_messages("../../secret", NODE, "block/0", "", [], [], {})
    assert missing.value.code == "CA0508"


@pytest.mark.parametrize("target", ["block/-1", "block/00", "block/1/extra"])
def test_a_target_is_a_canonical_item_key(target: str) -> None:
    with pytest.raises(DraftingError):
        payload(NODE, target)


def test_every_supported_fixture_item_can_use_its_typed_edit_adapter() -> None:

    from code_schema import read_content

    content = read_content(SALMON)
    seen = set()
    for node in content.nodes.values():
        targets = [f"block/{i}" for i, b in enumerate(node.blocks) if b.drafted]
        targets += [f"try/{q.id}" for q in node.questions]
        targets += [f"exam/{q.id}" for q in node.exam]
        if node.problem is not None:
            targets.append("problem")
        for target in targets:
            current = payload(node, target)
            changed = candidate_edit(node, target, current).run(node)
            assert payload(changed, target) == current
            seen.add(target.split("/")[0])
    assert seen == {"block", "try", "exam", "problem"}
