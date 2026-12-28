"""``embed()``: the one place that names the embedding model (ADR-019).

all-MiniLM-L6-v2 as ONNX, run in this process: the same files and the same
maths as Chroma's default, so vectors can be compared with the legacy store.
Another model means a new column and a full re-index, never an overwrite.
"""
import hashlib
import os
import tarfile
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
import requests
from django.conf import settings

EMBEDDING_DIMENSIONS = 384

MODEL_URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
MODEL_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
MODEL_FILES = ("model.onnx", "tokenizer.json")
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024


class EmbeddingError(Exception):
    """No embedding could be made. Search falls back to keywords (R5)."""


def embed(texts: list[str]) -> list[list[float]]:
    """One vector of 384 numbers, length 1, per text and in the same order.

    Text past ``RETRIEVAL_EMBED_MAX_TOKENS`` is ignored. Never downloads anything:
    raises EmbeddingError when the model is missing or fails.
    """
    if isinstance(texts, str):
        raise TypeError("embed() takes a list of texts, not one string.")
    if not texts:
        return []
    size = settings.RETRIEVAL_EMBED_BATCH_SIZE
    try:
        tokenizer, session = _load(
            str(settings.RETRIEVAL_EMBED_MODEL_DIR), settings.RETRIEVAL_EMBED_MAX_TOKENS
        )
        batches = [_run(tokenizer, session, texts[i : i + size]) for i in range(0, len(texts), size)]
    except EmbeddingError:
        raise
    except Exception as error:
        raise EmbeddingError(f"The embedding model failed: {type(error).__name__}.") from error
    vectors = np.concatenate(batches)
    if vectors.shape != (len(texts), EMBEDDING_DIMENSIONS):
        raise EmbeddingError(f"Expected {EMBEDDING_DIMENSIONS} numbers per text, got {vectors.shape[1]}.")
    return vectors.tolist()


@lru_cache(maxsize=1)
def _load(model_dir: str, max_tokens: int):
    """Tokenizer and model, loaded on first use and kept for the life of the process."""
    model, tokenizer_file = (Path(model_dir) / name for name in MODEL_FILES)
    if not (model.is_file() and tokenizer_file.is_file()):
        raise EmbeddingError(
            f"No embedding model in {model_dir}. Run: python manage.py um_download_embedding_model"
        )
    # Imported here so that only processes that embed pay for it.
    import onnxruntime
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_file))
    tokenizer.enable_truncation(max_length=max_tokens)
    tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
    # CPU everywhere, so a text gets the same vector on every machine.
    return tokenizer, onnxruntime.InferenceSession(str(model), providers=["CPUExecutionProvider"])


def _run(tokenizer, session, texts: list[str]) -> np.ndarray:
    encoded = tokenizer.encode_batch(list(texts))
    ids = np.array([e.ids for e in encoded], dtype=np.int64)
    mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
    tokens = session.run(
        None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
    )[0]
    # Mean over the real tokens, then length 1.
    weights = mask[:, :, None]
    means = (tokens * weights).sum(axis=1) / np.clip(weights.sum(axis=1), 1e-9, None)
    lengths = np.linalg.norm(means, axis=1, keepdims=True)
    return (means / np.clip(lengths, 1e-12, None)).astype(np.float32)


def download_model() -> Path:
    """Fetch the model into ``RETRIEVAL_EMBED_MODEL_DIR`` unless it is there already.

    Nothing is unpacked before the archive matches ``MODEL_SHA256``, and only
    the two files needed are taken out of it.
    """
    target = Path(settings.RETRIEVAL_EMBED_MODEL_DIR)
    if all((target / name).is_file() for name in MODEL_FILES):
        return target
    target.mkdir(parents=True, exist_ok=True)
    # Inside the target, so the final renames stay on one disk.
    with tempfile.TemporaryDirectory(dir=target) as work:
        archive = Path(work) / "model.tar.gz"
        _download(archive)
        with tarfile.open(archive, "r:gz") as tar:
            for name in MODEL_FILES:
                (Path(work) / name).write_bytes(tar.extractfile(f"onnx/{name}").read())
        for name in MODEL_FILES:
            os.replace(Path(work) / name, target / name)
    return target


def _download(path: Path) -> None:
    digest, received = hashlib.sha256(), 0
    with requests.get(MODEL_URL, stream=True, timeout=(10, 60)) as response, path.open("wb") as file:
        response.raise_for_status()
        for chunk in response.iter_content(1024 * 1024):
            received += len(chunk)
            if received > MAX_ARCHIVE_BYTES:
                raise EmbeddingError("The model archive is larger than expected.")
            digest.update(chunk)
            file.write(chunk)
    if digest.hexdigest() != MODEL_SHA256:
        raise EmbeddingError("The model archive does not match its checksum.")
