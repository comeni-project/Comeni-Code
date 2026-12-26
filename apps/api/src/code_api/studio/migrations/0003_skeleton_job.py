"""A skeleton import's run is a job (part 9 spec, J5): each existing import gets one from its old
fields, so it reads the same word after as before; then the old run fields go."""

from datetime import timedelta

import django.db.models.deletion
from django.db import migrations, models

MOVED = {"ready": "succeeded"}


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Import = apps.get_model("studio", "SkeletonImport")
    Job = apps.get_model("jobs", "Job")
    for made in Import.objects.all():
        state = MOVED.get(made.state, made.state)
        finished = state not in ("queued", "running")
        made.job = Job.objects.create(
            kind="skeleton",
            state=state,
            code=made.code[:6],
            requested_by_id=made.owner_id,
            created_at=made.created_at,
            started_at=made.started_at,
            deadline_at=(made.started_at or made.created_at) + timedelta(minutes=6),
            finished_at=(made.started_at or made.created_at) if finished else None,
        )
        made.save(update_fields=["job"])


class Migration(migrations.Migration):
    # Each step its own transaction: Postgres refuses to alter a table whose rows were just
    # written in the same one (pending trigger events).
    atomic = False

    dependencies = [("studio", "0002_proposal_job")]

    operations = [
        migrations.AddField(
            model_name="skeletonimport",
            name="job",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="skeletons",
                to="jobs.job",
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop, atomic=True),
        migrations.RemoveField(model_name="skeletonimport", name="state"),
        migrations.RemoveField(model_name="skeletonimport", name="code"),
        migrations.RemoveField(model_name="skeletonimport", name="started_at"),
        migrations.AlterField(
            model_name="skeletonimport",
            name="job",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="skeletons",
                to="jobs.job",
            ),
        ),
    ]
