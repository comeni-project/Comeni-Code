"""A record writes itself, beside its reader (second audit, part 8, R2): what each record of the
Salmon fixtures writes is what node.yaml and exam.yaml hold for it."""

import yaml
from places import SALMON

from code_schema.content import read_content
from code_schema.exam import EXAM_FIELD
from code_schema.images import IMAGE_FIELD
from code_schema.questions import TRY_FIELD
from code_schema.resources import RESOURCE_FIELD


def test_each_record_writes_what_its_file_holds() -> None:
    content = read_content(SALMON)
    assert content.nodes
    held = 0
    for node_id, node in content.nodes.items():
        folder = SALMON / content.folders[node_id]
        written = yaml.safe_load((folder / "node.yaml").read_text(encoding="utf-8"))
        assert [r.written for r in node.resources] == written.get(RESOURCE_FIELD, [])
        assert [i.written for i in node.images] == written.get(IMAGE_FIELD, [])
        assert [q.written for q in node.questions] == written.get(TRY_FIELD, [])
        exam = folder / "exam.yaml"
        if exam.exists():
            pool = yaml.safe_load(exam.read_text(encoding="utf-8"))[EXAM_FIELD]
            assert [q.written for q in node.exam] == pool
        held += len(node.resources) + len(node.questions) + len(node.exam)
    assert held > 50
