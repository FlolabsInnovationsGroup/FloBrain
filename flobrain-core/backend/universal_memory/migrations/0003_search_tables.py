"""The search tables beside um_memories (R3, 03-CONTRACTS.md section 9.2).

As in 0002, the keyword column and the search indexes exist on PostgreSQL only.
"""
import django.db.models.deletion
import django.utils.timezone
import pgvector.django
from django.db import migrations, models

# Table: the text its keyword search covers. A section is also found by its heading.
SEARCH_TEXT = {
    "rt_knowledge_chunks": "heading_path || ' ' || text",
    "rt_history_chunks": "text",
    "rt_document_chunks": "text",
}


def add_search(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    for table, text in SEARCH_TEXT.items():
        schema_editor.execute(
            f"ALTER TABLE {table} ADD COLUMN search tsvector "
            f"GENERATED ALWAYS AS (to_tsvector('english'::regconfig, {text})) STORED"
        )
        schema_editor.execute(f"CREATE INDEX {table}_search_gin ON {table} USING gin (search)")
        schema_editor.execute(f"CREATE INDEX {table}_embedding_hnsw ON {table} USING hnsw (embedding vector_cosine_ops)")


class Migration(migrations.Migration):

    dependencies = [
        ('brain', '0005_messagefeedback'),
        ('chat', '0004_chatattachment'),
        ('docs', '0003_alter_documentattachment_file'),
        ('teams', '0003_team_department_team_notion_team_id'),
        ('universal_memory', '0002_memory_search_columns'),
        ('users', '0005_account_security'),
    ]

    operations = [
        migrations.CreateModel(
            name='RetrievalLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('request_id', models.CharField(db_index=True, max_length=64)),
                ('reader', models.CharField(choices=[('main_chat', 'Main Chat'), ('room_bot', 'Room Bot'), ('website', 'Website'), ('buddy', 'Buddy')], max_length=16)),
                ('buddy_id', models.CharField(blank=True, db_index=True, max_length=64, null=True)),
                ('purpose', models.CharField(blank=True, default='', max_length=64)),
                ('plan', models.JSONField(blank=True, default=dict)),
                ('timings', models.JSONField(blank=True, default=dict)),
                ('counts', models.JSONField(blank=True, default=dict)),
                ('fallbacks', models.JSONField(blank=True, default=list)),
                ('disclosure_id', models.UUIDField(blank=True, null=True)),
                ('created_at', models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='users.user')),
            ],
            options={
                'db_table': 'rt_retrieval_log',
            },
        ),
        migrations.CreateModel(
            name='DocumentChunk',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.PositiveIntegerField(default=0)),
                ('text', models.TextField()),
                ('embedding', pgvector.django.VectorField(dimensions=384, editable=False, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('attachment', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='docs.documentattachment')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='users.user')),
            ],
            options={
                'db_table': 'rt_document_chunks',
                'constraints': [models.UniqueConstraint(fields=('attachment', 'position'), name='rt_document_unique_piece')],
            },
        ),
        migrations.CreateModel(
            name='HistoryChunk',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.PositiveIntegerField(default=0)),
                ('text', models.TextField()),
                ('embedding', pgvector.django.VectorField(dimensions=384, editable=False, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('is_summary', models.BooleanField(default=False)),
                ('first_message_id', models.BigIntegerField()),
                ('last_message_id', models.BigIntegerField()),
                ('date', models.DateTimeField()),
                ('brain_chat', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='brain.chat')),
                ('owner', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='users.user')),
                ('room', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='chat.chatroom')),
            ],
            options={
                'db_table': 'rt_history_chunks',
                'constraints': [models.CheckConstraint(condition=models.Q(models.Q(('brain_chat__isnull', False), ('owner__isnull', False), ('room__isnull', True)), models.Q(('brain_chat__isnull', True), ('owner__isnull', True), ('room__isnull', False)), _connector='OR'), name='rt_history_main_chat_or_room'), models.UniqueConstraint(condition=models.Q(('brain_chat__isnull', False)), fields=('brain_chat', 'first_message_id', 'is_summary', 'position'), name='rt_history_unique_chat_piece'), models.UniqueConstraint(condition=models.Q(('room__isnull', False)), fields=('room', 'first_message_id', 'is_summary', 'position'), name='rt_history_unique_room_piece')],
            },
        ),
        migrations.CreateModel(
            name='KnowledgeChunk',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.PositiveIntegerField(default=0)),
                ('text', models.TextField()),
                ('embedding', pgvector.django.VectorField(dimensions=384, editable=False, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('file_path', models.CharField(max_length=500)),
                ('file_hash', models.CharField(max_length=64)),
                ('heading_path', models.CharField(blank=True, default='', max_length=500)),
                ('folder', models.CharField(blank=True, db_index=True, default='', max_length=255)),
                ('type', models.CharField(db_index=True, max_length=64)),
                ('tags', models.JSONField(blank=True, default=list)),
                ('data_class', models.SmallIntegerField(choices=[(0, 'Public'), (1, 'Internal'), (2, 'Personal'), (3, 'Regulated')], db_index=True)),
                ('owner', models.CharField(blank=True, default='', max_length=255)),
                ('review_by', models.DateField(blank=True, null=True)),
                ('stale', models.BooleanField(default=False)),
                ('team', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='teams.team')),
            ],
            options={
                'db_table': 'rt_knowledge_chunks',
                'constraints': [models.UniqueConstraint(fields=('file_path', 'position'), name='rt_knowledge_unique_piece')],
            },
        ),
        # Going back drops the tables, and these with them.
        migrations.RunPython(add_search, migrations.RunPython.noop),
    ]
