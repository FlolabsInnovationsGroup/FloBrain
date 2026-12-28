"""Search columns on um_memories (R3, ADR-014).

PostgreSQL gets pgvector, the ``embedding`` and ``search`` columns and their
indexes. SQLite only gets an ``embedding`` column that stays empty, because
Django selects every model field; search does not run there.
"""
import pgvector.django
from django.db import DatabaseError, migrations

ENABLE_HELP = (
    "Universal Memory needs the pgvector extension, and it {problem}. This migration changed nothing. "
    "Locally: use the pgvector/pgvector:pg15 image from docker-compose.yml. Elsewhere: a "
    "database administrator runs CREATE EXTENSION vector; once in this database, then migrate again."
)

# Only active memories have search words, so one that is revoked or replaced
# leaves keyword search in the same statement that changes its status.
SEARCH_SQL = """
ALTER TABLE um_memories ADD COLUMN search tsvector GENERATED ALWAYS AS (
    CASE WHEN status = 'active'
    THEN to_tsvector('english'::regconfig, subject || ' ' || predicate || ' ' || value) END
) STORED;
CREATE INDEX um_memory_search_gin ON um_memories USING gin (search);
CREATE INDEX um_memory_embedding_hnsw ON um_memories USING hnsw (embedding vector_cosine_ops);
"""


def enable_pgvector(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT installed_version FROM pg_available_extensions WHERE name = 'vector'")
        row = cursor.fetchone()
        if row is None:
            raise RuntimeError(ENABLE_HELP.format(problem="is not available on this server"))
        if row[0] is not None:
            return
        try:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
        except DatabaseError as error:
            raise RuntimeError(ENABLE_HELP.format(problem="could not be enabled by this user")) from error


def add_search(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SEARCH_SQL)


def drop_search(apps, schema_editor):
    # Dropping a column drops its index too.
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("DROP INDEX um_memory_embedding_hnsw; ALTER TABLE um_memories DROP COLUMN search;")


class Migration(migrations.Migration):

    dependencies = [("universal_memory", "0001_initial")]

    operations = [
        # Going back leaves the extension: something else may use it.
        migrations.RunPython(enable_pgvector, migrations.RunPython.noop),
        migrations.AddField(
            model_name="canonicalmemory",
            name="embedding",
            field=pgvector.django.VectorField(dimensions=384, editable=False, null=True),
        ),
        migrations.RunPython(add_search, drop_search),
    ]
