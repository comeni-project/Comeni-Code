"""A revision keeps its text files as one map, by path (one-representation spec, N2)."""

import json
from typing import Any

from django.db import migrations, models


def _texts(revision: Any) -> dict[str, str]:
    texts = {"node.yaml": revision.node_yaml, "body.md": revision.body_md}
    for path, text in (
        ("exam.yaml", revision.exam_yaml),
        ("problem.yaml", revision.problem_yaml),
    ):
        if text:
            texts[path] = text
    if revision.provenance is not None:
        # As code_schema.provenance writes it, so the file reads as it did.
        written = json.dumps(
            revision.provenance, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2
        )
        texts["provenance.json"] = written + "\n"
    return texts | {f"figures/{name}": text for name, text in revision.figures.items()}


def gather(apps: Any, schema_editor: Any) -> None:
    for revision in apps.get_model("studio", "Revision").objects.iterator():
        revision.texts = _texts(revision)
        revision.save(update_fields=["texts"])


class Migration(migrations.Migration):
    dependencies = [("studio", "0021_request_title_key_v2")]

    operations = [
        migrations.AddField("revision", "texts", models.JSONField(default=dict)),
        migrations.RunPython(gather, migrations.RunPython.noop, elidable=True),
        migrations.AlterField("revision", "texts", models.JSONField()),
        *(
            migrations.RemoveField("revision", name)
            for name in (
                "node_yaml",
                "body_md",
                "exam_yaml",
                "problem_yaml",
                "figures",
                "provenance",
            )
        ),
    ]
