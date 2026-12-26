"""A route bundle's generation is a job (part 9 spec, J5): each existing bundle gets one from its
old fields, so it reads the same word after as before; then the old run fields go."""

from datetime import timedelta

import django.db.models.deletion
from django.db import migrations, models

MOVED = {"ready": "succeeded"}


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Bundle = apps.get_model("studio", "RouteBundle")
    Job = apps.get_model("jobs", "Job")
    for bundle in Bundle.objects.all():
        state = MOVED.get(bundle.state, bundle.state)
        since = bundle.started_at or bundle.queued_at
        bundle.job = Job.objects.create(
            kind="connecting-text",
            state=state,
            code=bundle.code[:6],
            created_at=bundle.queued_at,
            started_at=bundle.started_at,
            deadline_at=since + timedelta(minutes=2),
            finished_at=since if state not in ("queued", "running") else None,
        )
        bundle.save(update_fields=["job"])
        if bundle.call_id is not None:
            apps.get_model("ai", "AICall").objects.filter(pk=bundle.call_id).update(job=bundle.job)


class Migration(migrations.Migration):
    # Each step its own transaction: Postgres refuses to alter a table whose rows were just
    # written in the same one (pending trigger events).
    atomic = False

    dependencies = [("studio", "0003_skeleton_job"), ("ai", "0002_aicall_job")]

    operations = [
        migrations.AddField(
            model_name="routebundle",
            name="job",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="bundles",
                to="jobs.job",
            ),
        ),
        migrations.AddField(
            model_name="routebundle",
            name="by_hand",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop, atomic=True),
        migrations.RemoveField(model_name="routebundle", name="state"),
        migrations.RemoveField(model_name="routebundle", name="code"),
        migrations.RemoveField(model_name="routebundle", name="call"),
        migrations.RemoveField(model_name="routebundle", name="queued_at"),
        migrations.RemoveField(model_name="routebundle", name="started_at"),
        migrations.AlterField(
            model_name="routebundle",
            name="job",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="bundles",
                to="jobs.job",
            ),
        ),
    ]
