"""A request's grouping is a job (part 9 spec, J5): each existing request that was grouped gets one
from its old fields, so it reads the same word after as before; then the old fields go."""

from datetime import timedelta

import django.db.models.deletion
from django.db import migrations, models

MOVED = {"pending": "queued", "running": "running", "ready": "succeeded", "unavailable": "failed"}


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Request = apps.get_model("studio", "ContentRequest")
    Job = apps.get_model("jobs", "Job")
    for item in Request.objects.all():
        state = MOVED.get(item.grouping_state, "failed")
        since = item.grouping_started_at or item.created_at
        item.grouping_job = Job.objects.create(
            kind="request-grouping",
            state=state,
            created_at=since,
            started_at=item.grouping_started_at,
            deadline_at=since + timedelta(minutes=2),
            finished_at=since if state not in ("queued", "running") else None,
        )
        item.save(update_fields=["grouping_job"])


class Migration(migrations.Migration):
    # Each step its own transaction: Postgres refuses to alter a table whose rows were just
    # written in the same one (pending trigger events).
    atomic = False

    dependencies = [("studio", "0005_turn_job")]

    operations = [
        migrations.AddField(
            model_name="contentrequest",
            name="grouping_job",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="groupings",
                to="jobs.job",
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop, atomic=True),
        migrations.RemoveField(model_name="contentrequest", name="grouping_state"),
        migrations.RemoveField(model_name="contentrequest", name="grouping_started_at"),
    ]
