from django.core.management.color import no_style
from django.db import migrations


def reset_sequences(apps, schema_editor):
    models = [
        apps.get_model("interviews", "Interview"),
        apps.get_model("interviews", "Question"),
        apps.get_model("interviews", "EvaluationCriterion"),
    ]

    statements = schema_editor.connection.ops.sequence_reset_sql(
        no_style(),
        models,
    )

    for statement in statements:
        schema_editor.execute(statement)


class Migration(migrations.Migration):

    dependencies = [
        ("interviews", "0002_copy_legacy_data"),
    ]

    operations = [
        migrations.RunPython(
            reset_sequences,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
