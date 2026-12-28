"""Universal Memory tests for R3

Owner seat: M1. Roadmap task(s): R3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
import hashlib
import io
import tarfile
import tempfile
from pathlib import Path
from unittest import mock, skipUnless

import numpy as np
from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase, override_settings
from tokenizers import Tokenizer, models, pre_tokenizers

from universal_memory.retrieval import embeddings
from universal_memory.retrieval.embeddings import EMBEDDING_DIMENSIONS, EmbeddingError, embed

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
        self.skipTest("R3 not implemented")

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
