from django.db import migrations


def copy_legacy_data(apps, schema_editor):
    connection = schema_editor.connection

    legacy_tables = {
        "apps_interview",
        "apps_question",
        "apps_evaluationcriterion",
    }

    existing_tables = set(connection.introspection.table_names())
    found_tables = legacy_tables.intersection(existing_tables)

    # Banco novo ou banco temporário de testes: não há dados legados.
    if not found_tables:
        return

    # Evita transferências incompletas.
    missing_tables = legacy_tables - existing_tables

    if missing_tables:
        raise RuntimeError(
            "Migração interrompida: faltam tabelas legadas: "
            + ", ".join(sorted(missing_tables))
        )

    quote = connection.ops.quote_name

    schema_editor.execute(
        f"""
        INSERT INTO {quote("interviews_interview")} (
            id,
            title,
            slug,
            description,
            area,
            difficulty,
            estimated_minutes,
            is_published,
            created_at,
            updated_at
        )
        SELECT
            id,
            title,
            slug,
            description,
            area,
            difficulty,
            estimated_minutes,
            is_published,
            created_at,
            updated_at
        FROM {quote("apps_interview")}
        """
    )

    schema_editor.execute(
        f"""
        INSERT INTO {quote("interviews_question")} (
            id,
            statement,
            reference_answer,
            topic,
            position,
            interview_id
        )
        SELECT
            id,
            statement,
            reference_answer,
            topic,
            position,
            interview_id
        FROM {quote("apps_question")}
        """
    )

    schema_editor.execute(
        f"""
        INSERT INTO {quote("interviews_evaluationcriterion")} (
            id,
            description,
            position,
            question_id
        )
        SELECT
            id,
            description,
            position,
            question_id
        FROM {quote("apps_evaluationcriterion")}
        """
    )


class Migration(migrations.Migration):

    dependencies = [
        ("interviews", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            copy_legacy_data,
            reverse_code=migrations.RunPython.noop,
        ),
    ]