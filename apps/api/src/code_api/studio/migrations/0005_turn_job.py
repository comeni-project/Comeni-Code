"""An assistant turn's call is a job (part 9 spec, J5): each existing turn gets one from its old
fields, so it reads the same word after as before; then the old run fields go."""

from datetime import timedelta

import django.db.models.deletion
from django.db import migrations, models

MOVED = {"ready": "succeeded"}


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Turn = apps.get_model("studio", "AssistantTurn")
    Job = apps.get_model("jobs", "Job")
    for turn in Turn.objects.select_related("session"):
        state = MOVED.get(turn.state, turn.state)
        turn.job = Job.objects.create(
            kind="assistant-turn",
            state=state,
            code=turn.code[:6],
            requested_by_id=turn.session.owner_id,
            created_at=turn.created_at,
            started_at=turn.created_at,
            deadline_at=turn.created_at + timedelta(minutes=2),
            finished_at=turn.created_at if state != "running" else None,
        )
        turn.save(update_fields=["job"])


class Migration(migrations.Migration):
    # Each step its own transaction: Postgres refuses to alter a table whose rows were just
    # written in the same one (pending trigger events).
    atomic = False

    dependencies = [("studio", "0004_bundle_job")]

    operations = [
        migrations.AddField(
            model_name="assistantturn",
            name="job",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="turns",
                to="jobs.job",
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop, atomic=True),
        migrations.RemoveField(model_name="assistantturn", name="state"),
        migrations.RemoveField(model_name="assistantturn", name="code"),
        migrations.AlterField(
            model_name="assistantturn",
            name="job",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="turns",
                to="jobs.job",
            ),
        ),
    ]
