
from django.db import migrations


def populate_search_vectors(apps, schema_editor):
    Chunk = apps.get_model("rag", "Chunk")

    table_name = schema_editor.quote_name(
        Chunk._meta.db_table
    )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"""
            UPDATE {table_name}
            SET search_vector = to_tsvector(
                'simple',
                COALESCE(text, '')
            )
            WHERE search_vector IS NULL;
            """
        )


def reverse_search_vectors(apps, schema_editor):
    Chunk = apps.get_model("rag", "Chunk")

    table_name = schema_editor.quote_name(
        Chunk._meta.db_table
    )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"""
            UPDATE {table_name}
            SET search_vector = NULL;
            """
        )


class Migration(migrations.Migration):

    dependencies = [
        ("rag", "0008_chunk_search_vector_and_more"),
    ]

    operations = [
        migrations.RunPython(
            populate_search_vectors,
            reverse_search_vectors,
        ),
    ]
