"""Universal Memory tests for R3: the rt_* search tables (03-CONTRACTS.md section 9.2).

Owner seat: M1. Filling the tables is tested by R8 (history, documents) and R10
(knowledge); who may read which row by R5 and R9.
"""
from datetime import timedelta
from unittest import skipUnless

from django.contrib import admin
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.utils import timezone
from pgvector.django import CosineDistance

from brain.models import Chat
from chat.models import ChatRoom, ChatRoomResource
from docs.models import DocumentAttachment
from teams.models import Team
from universal_memory.models import DocumentChunk, HistoryChunk, KnowledgeChunk, RetrievalLog
from universal_memory.retrieval.embeddings import EMBEDDING_DIMENSIONS
from universal_memory.tests.test_r3_pgvector_store import NEEDS_POSTGRES, ON_POSTGRES, axis
from users.models import User

CHUNK_MODELS = (KnowledgeChunk, HistoryChunk, DocumentChunk)


class IndexTableTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="a@example.test")
        self.chat = Chat.objects.create(user=self.user)
        self.room = ChatRoom.objects.create(created_by=User.objects.create(email="b@example.test"))
        self.file = DocumentAttachment.objects.create(name="guide.pdf", uploaded_by=self.user)

    def knowledge(self, text="Refunds take five days.", **fields):
        return KnowledgeChunk.objects.create(**{
            "file_path": "support/refunds.md", "file_hash": "h", "type": "policy", "data_class": 1, "text": text, **fields,
        })

    def turn(self, text="We launch in May.", **fields):
        source = {} if "room" in fields else {"brain_chat": self.chat, "owner": self.user}
        return HistoryChunk.objects.create(**{
            **source, "first_message_id": 1, "last_message_id": 2, "date": timezone.now(), "text": text, **fields,
        })

    def piece(self, text="Chapter one.", **fields):
        return DocumentChunk.objects.create(**{"attachment": self.file, "owner": self.user, "text": text, **fields})

    def refused(self, make, **fields):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make(**fields)


class ChunkRulesTests(IndexTableTestCase):
    def test_vectors_have_the_size_embed_returns(self):
        for model in CHUNK_MODELS:
            self.assertEqual(model._meta.get_field("embedding").dimensions, EMBEDDING_DIMENSIONS)

    def test_a_retry_cannot_store_a_piece_twice(self):
        for make in (self.knowledge, self.turn, self.piece):
            make()
            self.refused(make)
            make(position=1)
        self.turn(room=self.room)
        self.refused(self.turn, room=self.room)
        self.turn(is_summary=True)  # a summary may start at the same message as a turn

    def test_history_belongs_to_a_main_chat_or_a_room(self):
        self.refused(self.turn, brain_chat=None, owner=None)
        self.refused(self.turn, owner=None)
        self.refused(self.turn, room=self.room, brain_chat=self.chat, owner=self.user)
        self.refused(self.turn, room=self.room, owner=self.user)  # a room turn is nobody's own

    def test_knowledge_needs_its_data_class(self):
        self.refused(self.knowledge, data_class=None)
        with self.assertRaises(IntegrityError), transaction.atomic():
            KnowledgeChunk.objects.create(file_path="a.md", file_hash="h", type="policy", text="x")

    def test_str_never_shows_the_text(self):
        for row in (self.knowledge("oolong-7731"), self.turn("oolong-7731"), self.piece("oolong-7731")):
            self.assertNotIn("oolong", str(row))


class DeletedSourceTests(IndexTableTestCase):
    """08-SECURITY.md: nothing deleted stays searchable."""

    def test_deleting_the_source_deletes_its_copies(self):
        for make, source in ((self.turn, self.chat), (self.piece, self.file)):
            row = make()
            source.delete()
            self.assertFalse(type(row).objects.exists())
        self.turn(room=self.room)
        self.room.delete()
        self.assertFalse(HistoryChunk.objects.exists())

    def test_deleting_the_account_keeps_only_room_history(self):
        self.turn()
        self.piece()
        in_room = self.turn(room=self.room)
        self.user.delete()
        self.assertEqual(list(HistoryChunk.objects.all()), [in_room])
        self.assertFalse(DocumentChunk.objects.exists())

    def test_deleting_a_team_never_opens_its_knowledge_to_everyone(self):
        team = Team.objects.create(name="Support", created_by=self.user)
        self.knowledge(team=team)
        for_all = self.knowledge(file_path="company/holidays.md")
        team.delete()
        self.assertEqual(list(KnowledgeChunk.objects.all()), [for_all])

    def test_unsharing_a_file_works_at_once(self):
        """One stored copy; the links decide which rooms can read it."""
        self.piece()
        other = ChatRoom.objects.create(created_by=self.user)
        links = [ChatRoomResource.objects.create(room=room, attachment=self.file) for room in (self.room, other)]

        def readable(room):
            shared = ChatRoomResource.objects.filter(room=room).values("attachment")
            return DocumentChunk.objects.filter(attachment__in=shared).count()

        self.assertEqual((readable(self.room), readable(other)), (1, 1))
        links[0].delete()
        self.assertEqual((readable(self.room), readable(other)), (0, 1))


@skipUnless(ON_POSTGRES, NEEDS_POSTGRES)
class ChunkSearchTests(IndexTableTestCase):
    def keyword(self, model, text):
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT id FROM {model._meta.db_table} WHERE search @@ websearch_to_tsquery('english', %s)", [text]
            )
            return {row[0] for row in cursor.fetchall()}

    def test_each_table_finds_by_vector_and_by_keyword(self):
        for make in (self.knowledge, self.turn, self.piece):
            near = make("The launches are in May.", embedding=axis(1, 0.1))
            far = make("Lunch is at noon.", embedding=axis(0, 1), position=1)
            model = type(near)
            with self.subTest(model.__name__):
                self.assertEqual(list(model.objects.order_by(CosineDistance("embedding", axis(1)))), [near, far])
                self.assertEqual(self.keyword(model, "launch"), {near.id})

    def test_knowledge_is_found_by_its_heading(self):
        chunk = self.knowledge("Five days.", heading_path="Support > Refunds")
        self.assertEqual(self.keyword(KnowledgeChunk, "refund"), {chunk.id})

    def test_every_table_has_both_indexes_and_they_fit(self):
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
            for model in CHUNK_MODELS:
                table = model._meta.db_table
                for index, clause, value in (
                    (f"{table}_embedding_hnsw", "ORDER BY embedding <=> %s::vector LIMIT 5", str(axis(1))),
                    (f"{table}_search_gin", "WHERE search @@ websearch_to_tsquery('english', %s)", "tea"),
                ):
                    cursor.execute(f"EXPLAIN SELECT id FROM {table} {clause}", [value])
                    self.assertIn(index, str(cursor.fetchall()))


class RetrievalLogTests(IndexTableTestCase):
    def log(self, **fields):
        return RetrievalLog.objects.create(**{"request_id": "req-1", "reader": "main_chat", "user": self.user, **fields})

    def test_never_stores_the_question(self):
        self.log(plan={"indexes": ["memories"], "query_count": 2}, counts={"memories": 3})
        for fields in (
            {"plan": {"queries": ["oolong"]}}, {"plan": {"steps": [{"question": "oolong"}]}},
            {"counts": {"text": "oolong"}}, {"fallbacks": [{"value": "oolong"}]}, {"timings": {"query": "oolong"}},
        ):
            with self.assertRaises(ValueError) as caught:
                self.log(**fields)
            self.assertNotIn("oolong", str(caught.exception))
        self.assertEqual(RetrievalLog.objects.count(), 1)

    def test_is_append_only_and_outlives_the_user(self):
        row = self.log()
        row.created_at -= timedelta(days=1)
        with self.assertRaises(TypeError):
            row.save()
        self.user.delete()
        self.assertIsNone(RetrievalLog.objects.get().user_id)

    def test_admin_shows_the_log_read_only_and_no_chunk_table(self):
        self.assertFalse(any(admin.site.is_registered(model) for model in CHUNK_MODELS))
        log_admin = admin.site.get_model_admin(RetrievalLog)
        self.assertFalse(log_admin.has_add_permission(None) or log_admin.has_change_permission(None))
        self.assertNotIn("plan", log_admin.list_display)
