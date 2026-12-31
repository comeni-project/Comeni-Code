"""A landing keeps the repository it began in. Until now that was the setting's, for all of them."""

from django.apps.registry import Apps
from django.conf import settings
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def fill(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    Landing = apps.get_model("landing", "Landing")
    Landing.objects.filter(repository="").update(repository=settings.CODE_CONTENT_REPOSITORY)


class Migration(migrations.Migration):
    dependencies = [("landing", "0002_githublink")]

    operations = [
        migrations.AddField(
            "landing",
            "repository",
            models.TextField(blank=True, default=""),
            preserve_default=False,
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
