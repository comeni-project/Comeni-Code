"""A proposal's run is a job (part 9 spec, J5): each existing proposal gets one, from its old
fields, so it reads the same word after as before; then the old run fields go."""

from datetime import timedelta

import django.db.models.deletion
from django.db import migrations, models

# Old run state, then: the job's state, and what a person did with it.
MOVED = {
    "queued": ("queued", ""),
    "running": ("running", ""),
    "ready": ("succeeded", ""),
    "refused": ("refused", ""),
    "failed": ("failed", ""),
    "accepted": ("succeeded", "accepted"),
}


def forwards(apps, schema_editor):  # type: ignore[no-untyped-def]
    Proposal = apps.get_model("studio", "DraftProposal")
    Job = apps.get_model("jobs", "Job")
    for proposal in Proposal.objects.all():
        state, outcome = MOVED.get(proposal.state, (None, proposal.state))
        if state is None:  # discarded: its run answered, or was stopped
            state = "succeeded" if proposal.call_id else "cancelled"
        finished = state not in ("queued", "running")
        proposal.job = Job.objects.create(
            kind="ai-drafting",
            state=state,
            code=proposal.code[:6],
            detail=proposal.detail,
            requested_by_id=proposal.requested_by_id,
            created_at=proposal.created_at,
            started_at=proposal.started_at,
            deadline_at=proposal.deadline_at or proposal.created_at + timedelta(minutes=5),
            finished_at=(proposal.deadline_at or proposal.created_at) if finished else None,
        )
        proposal.outcome = outcome
        proposal.save(update_fields=["job", "outcome"])


class Migration(migrations.Migration):
    # Each step its own transaction: Postgres refuses to alter a table whose rows were just
    # written in the same one (pending trigger events).
    atomic = False

    dependencies = [
        ("jobs", "0001_initial"),
        ("studio", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="draftproposal",
            name="job",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="proposals",
                to="jobs.job",
            ),
        ),
        migrations.AddField(
            model_name="draftproposal",
            name="outcome",
            field=models.CharField(blank=True, max_length=16),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop, atomic=True),
        migrations.RemoveField(model_name="draftproposal", name="state"),
        migrations.RemoveField(model_name="draftproposal", name="code"),
        migrations.RemoveField(model_name="draftproposal", name="detail"),
        migrations.RemoveField(model_name="draftproposal", name="started_at"),
        migrations.RemoveField(model_name="draftproposal", name="deadline_at"),
        migrations.AlterField(
            model_name="draftproposal",
            name="job",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="proposals",
                to="jobs.job",
            ),
        ),
    ]
