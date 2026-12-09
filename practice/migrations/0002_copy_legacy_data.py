from django.db import migrations


def copy_legacy_data(apps, schema_editor):
    connection = schema_editor.connection

    legacy_tables = {
        "apps_interviewsession",
        "apps_answer",
        "apps_criterionassessment",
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
        INSERT INTO {quote("practice_interviewsession")} (
            id,
            status,
            started_at,
            completed_at,
            interview_id,
            user_id
        )
        SELECT
            id,
            status,
            started_at,
            completed_at,
            interview_id,
            user_id
        FROM {quote("apps_interviewsession")}
        """
    )

    schema_editor.execute(
        f"""
        INSERT INTO {quote("practice_answer")} (
            id,
            response,
            created_at,
            updated_at,
            question_id,
            session_id
        )
        SELECT
            id,
            response,
            created_at,
            updated_at,
            question_id,
            session_id
        FROM {quote("apps_answer")}
        """
    )

    schema_editor.execute(
        f"""
        INSERT INTO {quote("practice_criterionassessment")} (
            id,
            met,
            evaluated_at,
            answer_id,
            criterion_id
        )
        SELECT
            id,
            met,
            evaluated_at,
            answer_id,
            criterion_id
        FROM {quote("apps_criterionassessment")}
        """
    )


class Migration(migrations.Migration):

    dependencies = [
        ("practice", "0001_initial"),
        ("interviews", "0002_copy_legacy_data"),
    ]

    operations = [
        migrations.RunPython(
            copy_legacy_data,
            reverse_code=migrations.RunPython.noop,
        ),
    ]