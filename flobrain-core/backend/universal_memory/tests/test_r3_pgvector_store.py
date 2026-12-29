"""Universal Memory tests for R3

Owner seat: M1. Roadmap task(s): R3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
import hashlib
import importlib
import io
import tarfile
import tempfile
from pathlib import Path
from unittest import mock, skipUnless

import numpy as np
from django.conf import settings
from django.core.management import CommandError, call_command
from django.db import DataError, ProgrammingError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from pgvector.django import CosineDistance
from tokenizers import Tokenizer, models, pre_tokenizers

from universal_memory.models import CanonicalMemory
from universal_memory.retrieval import embeddings
from universal_memory.retrieval.embeddings import EMBEDDING_DIMENSIONS, EmbeddingError, embed
from universal_memory.tests.test_s1_1_domain import DomainTestCase, make_candidate, make_space

ON_POSTGRES = connection.vendor == "postgresql"
NEEDS_POSTGRES = "needs PostgreSQL with pgvector: runs in the test-postgres CI job"

REAL_MODEL = all((Path(settings.RETRIEVAL_EMBED_MODEL_DIR) / name).is_file() for name in embeddings.MODEL_FILES)


class FakeSession:
    """Stands in for the ONNX model: a fixed vector per token, and noise where padding is."""

    def __init__(self, dimensions=EMBEDDING_DIMENSIONS):
        self.table = np.random.default_rng(7).normal(size=(10, dimensions)).astype(np.float32)
        self.batches = []

    def run(self, _outputs, inputs):
        ids, mask = inputs["input_ids"], inputs["attention_mask"]
        self.batches.append(ids.shape)
        return [np.where(mask[:, :, None] == 1, self.table[ids], 1000.0)]


class EmbedTestCase(SimpleTestCase):
    """A real tokenizer with ten words, a fake model, and no network."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name) / "model"
        self.dir.mkdir()
        words = ["[PAD]", "[UNK]", "tea", "oolong", "sencha", "user", "likes", "server", "room", "floor"]
        tokenizer = Tokenizer(models.WordLevel({word: i for i, word in enumerate(words)}, unk_token="[UNK]"))
        tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
        tokenizer.save(str(self.dir / "tokenizer.json"))
        (self.dir / "model.onnx").write_bytes(b"fake")

        self.session = FakeSession()
        self.network = mock.Mock(side_effect=AssertionError("no network in tests"))
        overrides = override_settings(
            RETRIEVAL_EMBED_MODEL_DIR=str(self.dir), RETRIEVAL_EMBED_BATCH_SIZE=2, RETRIEVAL_EMBED_MAX_TOKENS=4
        )
        overrides.enable()
        self.addCleanup(overrides.disable)
        for target, new in (
            ("onnxruntime.InferenceSession", lambda *args, **kwargs: self.session),
            ("universal_memory.retrieval.embeddings.requests.get", self.network),
        ):
            patch = mock.patch(target, new)
            patch.start()
            self.addCleanup(patch.stop)
        embeddings._load.cache_clear()
        self.addCleanup(embeddings._load.cache_clear)


class R3PgvectorStoreTestsDb(TestCase):
    def test_vector_extension_available_on_postgres(self):
        """R3: SELECT '[1,2,3]'::vector works in dev, CI and staging, and the search tests run on Postgres in CI."""
        if not ON_POSTGRES:
            self.skipTest(NEEDS_POSTGRES)
        with connection.cursor() as cursor:
            cursor.execute("SELECT '[1,2,3]'::vector <=> '[1,2,3]'::vector")
            self.assertEqual(cursor.fetchone()[0], 0)

    def test_index_tables_rebuild_from_sources(self):
        """R3: Each table can be rebuilt from its source by one command, and the row counts match the source."""
        self.skipTest("R3 not implemented")


class R3PgvectorStoreTestsUnit(EmbedTestCase):
    def test_embed_returns_384_dimensions(self):
        """R3: 384 numbers per text. The one place to swap the model (embed)."""
        vectors = embed(["user likes tea", "server room"])
        self.assertEqual([len(vector) for vector in vectors], [384, 384])
        for vector in vectors:
            self.assertIs(type(vector[0]), float)
            self.assertAlmostEqual(sum(x * x for x in vector), 1.0, places=5)

    def test_a_text_gets_the_same_vector_alone_and_in_a_batch(self):
        texts = ["tea", "user likes oolong tea", "server room", "sencha", "floor"]
        together = embed(texts)
        self.assertEqual(self.session.batches, [(2, 4), (2, 2), (1, 1)])  # in twos, padded to the longest
        for text, vector in zip(texts, together):
            np.testing.assert_allclose(vector, embed([text])[0], atol=1e-6)
        self.assertGreater(np.abs(np.subtract(together[0], together[3])).max(), 0.01)

    def test_long_text_is_cut_at_the_limit(self):
        self.assertEqual(embed(["tea tea oolong user"]), embed(["tea tea oolong user server room floor"]))

    def test_odd_input(self):
        self.assertEqual(embed([]), [])
        self.assertEqual(self.session.batches, [])
        with self.assertRaises(TypeError):
            embed("tea")

    def test_failures_are_one_error_without_the_text(self):
        """R5 relies on this to fall back to keyword search."""
        self.session.run = mock.Mock(side_effect=RuntimeError("bad input: oolong"))
        with self.assertRaises(EmbeddingError) as caught:
            embed(["oolong"])
        self.assertNotIn("oolong", str(caught.exception))
        embeddings._load.cache_clear()
        self.session = FakeSession(dimensions=100)
        with self.assertRaisesMessage(EmbeddingError, "got 100"):
            embed(["tea"])

    def test_missing_model_is_reported_and_never_downloaded(self):
        (self.dir / "model.onnx").unlink()
        with self.assertRaisesMessage(EmbeddingError, "um_download_embedding_model"):
            embed(["tea"])
        self.network.assert_not_called()


class EmbeddingModelDownloadTests(EmbedTestCase):
    def setUp(self):
        super().setUp()
        for name in embeddings.MODEL_FILES:
            (self.dir / name).unlink()
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            for name in ("onnx/model.onnx", "onnx/tokenizer.json", "onnx/vocab.txt", "../escaped.txt"):
                info = tarfile.TarInfo(name)
                info.size = len(name)
                tar.addfile(info, io.BytesIO(name.encode()))
        self.archive = buffer.getvalue()
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.iter_content.return_value = [self.archive[:50], self.archive[50:]]
        self.network.side_effect = None
        self.network.return_value = response

    def command(self):
        out = io.StringIO()
        call_command("um_download_embedding_model", stdout=out)
        return out.getvalue()

    def test_installs_only_the_needed_files_once(self):
        with mock.patch.object(embeddings, "MODEL_SHA256", hashlib.sha256(self.archive).hexdigest()):
            self.assertIn(str(self.dir), self.command())
            self.command()
        self.network.assert_called_once()
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["model.onnx", "tokenizer.json"])
        self.assertEqual((self.dir / "model.onnx").read_bytes(), b"onnx/model.onnx")
        self.assertEqual([p.name for p in self.dir.parent.iterdir()], ["model"])

    def test_wrong_checksum_or_size_installs_nothing(self):
        with self.assertRaisesMessage(CommandError, "checksum"):
            self.command()
        with mock.patch.object(embeddings, "MAX_ARCHIVE_BYTES", 10), self.assertRaisesMessage(CommandError, "larger"):
            self.command()
        self.assertEqual(list(self.dir.iterdir()), [])


@skipUnless(REAL_MODEL, "embedding model not downloaded: manage.py um_download_embedding_model")
class RealEmbeddingModelTests(SimpleTestCase):
    def test_vectors_match_chroma(self):
        """ADR-019: the model Chroma uses today. Numbers taken from chromadb 1.5.9 on 2026-12-28."""
        tea, question, room = np.array(
            embed(["The user prefers oolong tea.", "Which tea do they like?", "The server room is on floor 3."])
        )
        np.testing.assert_allclose(tea[:6], [-0.0277, -0.02447, 0.01606, 0.03571, -0.02814, -0.02844], atol=1e-4)
        self.assertGreater(tea @ question, 0.6)
        self.assertLess(tea @ room, 0.2)


def axis(*numbers):
    """A vector of zeros with the given first numbers."""
    return [*map(float, numbers), *[0.0] * (EMBEDDING_DIMENSIONS - len(numbers))]


class IndexedMemoryTestCase(DomainTestCase):
    def add(self, value, vector):
        """An approved memory whose vector is filled in, as the R4 worker will do."""
        memory_id = self.approve(make_candidate(self.space, value)).memory_id
        CanonicalMemory.objects.filter(id=memory_id).update(embedding=vector)
        return memory_id

    def vector(self, memory_id):
        return CanonicalMemory.objects.get(id=memory_id).embedding


class StaleVectorTests(IndexedMemoryTestCase):
    """A vector never outlives the text or the status it was made for. Runs on every database."""

    def test_column_matches_the_model(self):
        self.assertEqual(CanonicalMemory._meta.get_field("embedding").dimensions, EMBEDDING_DIMENSIONS)
        self.assertIsNone(self.vector(self.approve(make_candidate(self.space)).memory_id))

    def test_edit_clears_the_vector_only_when_the_text_changes(self):
        memory_id = self.add("oolong", axis(1))
        self.update(memory_id, {"tags": ["drinks"]})
        self.assertEqual(list(self.vector(memory_id)), axis(1))
        self.update(memory_id, {"value": "sencha"}, version=2)
        self.assertIsNone(self.vector(memory_id))

    def test_revoke_and_supersede_clear_the_vector(self):
        revoked, old, new = (self.add(value, axis(1)) for value in ("oolong", "sencha", "matcha"))
        self.service.revoke_memory(self.ctx, revoked, actor_id=self.user.id)
        self.service.supersede(self.ctx, old, new, actor_id=self.user.id)
        self.assertEqual([self.vector(m) is None for m in (revoked, old, new)], [True, True, False])


@skipUnless(ON_POSTGRES, NEEDS_POSTGRES)
class MemorySearchTests(IndexedMemoryTestCase):
    def nearest(self, vector):
        rows = CanonicalMemory.objects.filter(space=self.space, embedding__isnull=False)
        return list(rows.order_by(CosineDistance("embedding", vector)).values_list("id", flat=True))

    def keyword(self, text):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM um_memories WHERE space_id = %s AND search @@ websearch_to_tsquery('english', %s)",
                [self.space.id, text],
            )
            return {row[0] for row in cursor.fetchall()}

    def test_finds_by_vector_and_by_keyword(self):
        tea, room = self.add("oolong teas", axis(1, 0.1)), self.add("the server room", axis(0, 1))
        self.assertEqual(self.nearest(axis(1)), [tea, room])
        self.assertEqual(self.nearest(axis(0, 1)), [room, tea])
        self.assertEqual(self.keyword("tea"), {tea})  # word forms match
        self.assertEqual(self.keyword("drinks -server"), {tea})  # the predicate counts too

    def test_memories_out_of_use_are_not_found(self):
        revoked, old, new = (self.add(f"{value} tea", axis(1)) for value in ("oolong", "sencha", "matcha"))
        self.assertEqual(self.keyword("tea"), {revoked, old, new})
        self.service.revoke_memory(self.ctx, revoked, actor_id=self.user.id)
        self.service.supersede(self.ctx, old, new, actor_id=self.user.id)
        self.assertEqual(self.keyword("tea"), {new})
        self.assertEqual(self.nearest(axis(1)), [new])

    def test_edited_text_is_searchable_at_once(self):
        memory_id = self.add("oolong", axis(1))
        self.update(memory_id, {"value": "sencha"})
        self.assertEqual((self.keyword("oolong"), self.keyword("sencha")), (set(), {memory_id}))

    def test_other_sizes_are_refused(self):
        with self.assertRaises(DataError), transaction.atomic():
            self.add("oolong", [1.0, 2.0])

    def test_both_indexes_fit_their_queries(self):
        queries = {
            "um_memory_embedding_hnsw": ("SELECT id FROM um_memories ORDER BY embedding <=> %s::vector LIMIT 5", str(axis(1))),
            "um_memory_search_gin": ("SELECT id FROM um_memories WHERE search @@ websearch_to_tsquery('english', %s)", "tea"),
        }
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
            for index, (query, value) in queries.items():
                cursor.execute("EXPLAIN " + query, [value])
                self.assertIn(index, str(cursor.fetchall()))


class SearchMigrationTests(TransactionTestCase):
    def migrate(self, name=None):
        """To the named migration, or to the newest one."""
        executor = MigrationExecutor(connection)
        newest = executor.loader.graph.leaf_nodes("universal_memory")
        executor.migrate([("universal_memory", name)] if name else newest)

    def columns(self):
        with connection.cursor() as cursor:
            return {c.name for c in connection.introspection.get_table_description(cursor, "um_memories")}

    def test_back_and_forward_keeps_the_memories(self):
        self.addCleanup(self.migrate)
        user, space = make_space("a@example.test")
        memory = CanonicalMemory.objects.create(
            space=space, created_by=user, kind="fact", subject="user", predicate="drinks", value="oolong", content_hash="h"
        )
        added = {"embedding", "search"} if ON_POSTGRES else {"embedding"}
        self.assertLessEqual(added, self.columns())
        self.migrate("0001_initial")
        self.assertFalse({"embedding", "search"} & self.columns())
        self.migrate("0002_memory_search_columns")
        self.assertLessEqual(added, self.columns())
        memory.refresh_from_db()
        self.assertEqual((memory.value, memory.embedding), ("oolong", None))

    def test_search_tables_back_and_forward(self):
        self.addCleanup(self.migrate)
        tables = {"rt_knowledge_chunks", "rt_history_chunks", "rt_document_chunks", "rt_retrieval_log"}
        self.assertLessEqual(tables, set(connection.introspection.table_names()))
        self.migrate("0002_memory_search_columns")
        self.assertFalse(tables & set(connection.introspection.table_names()))
        self.migrate()
        self.assertLessEqual(tables, set(connection.introspection.table_names()))


class EnablePgvectorTests(SimpleTestCase):
    def enable(self, row, error=None):
        editor = mock.MagicMock()
        editor.connection.vendor = "postgresql"
        cursor = editor.connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = row
        cursor.execute.side_effect = [None, error]
        importlib.import_module("universal_memory.migrations.0002_memory_search_columns").enable_pgvector(None, editor)
        return cursor.execute.call_count

    def test_only_creates_the_extension_when_needed(self):
        self.assertEqual(self.enable(("0.8.0",)), 1)
        self.assertEqual(self.enable((None,)), 2)

    def test_says_what_to_do_when_it_cannot(self):
        with self.assertRaisesMessage(RuntimeError, "not available on this server"):
            self.enable(None)
        with self.assertRaisesMessage(RuntimeError, "CREATE EXTENSION vector"):
            self.enable((None,), ProgrammingError("permission denied"))
