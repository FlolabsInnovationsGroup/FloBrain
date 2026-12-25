"""The contract between provider adapters and the import pipeline.

Pinned in ``04-INTERFACES.md`` section 6 and ``03-CONTRACTS.md`` section 6;
changing a field or signature needs an entry in ``07-DECISIONS-NEEDED.md``.
Interface only: no adapter is implemented here. This module imports nothing from
the models or services, so adapters stay isolated from storage and extraction.
"""
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class NormalizedMessage:
    message_id: str
    role: str  # "user" | "assistant" | "system" | "tool" | "unknown"
    text: str
    timestamp: datetime | None
    parent_id: str | None  # branching conversations
    metadata: dict  # provider-specific extras, never used for authorization


@dataclass(frozen=True)
class NormalizedRecord:
    record_id: str  # stable within the archive (conversation id)
    provider: str  # "chatgpt" | "claude" | "gemini" | "flobrain" | "other"
    title: str
    created_at: datetime | None
    updated_at: datetime | None
    messages: tuple[NormalizedMessage, ...]
    source_path: str  # path inside the archive, for diagnostics
    diagnostics: tuple[str, ...]  # non-fatal parser notes


@dataclass(frozen=True)
class Capabilities:
    provider: str
    adapter_version: str  # semver
    formats: tuple[str, ...]  # "zip", "json", "md"
    methods: tuple[str, ...]  # "archive_upload", "paste"
    limitations: tuple[str, ...]
    required_configuration: tuple[str, ...]


@dataclass(frozen=True)
class ArchiveManifest:
    provider: str
    root: str  # quarantine directory, already safely extracted by services/storage
    entries: tuple[str, ...]  # relative paths, validated: no "..", no absolute, no symlinks
    detected_files: dict[str, str]  # logical name -> relative path
    diagnostics: tuple[str, ...]


@dataclass(frozen=True)
class Checkpoint:
    last_record_id: str | None
    position: int  # records already yielded


class AdapterError(Exception):
    """Base class of every error an adapter raises on purpose."""


class UnsupportedFormat(AdapterError):
    """The archive is not one this adapter can read; the message says why."""


class BaseMemoryAdapter(ABC):
    """Turns one provider's validated archive into normalized records."""

    provider: str
    version: str

    @abstractmethod
    def detect(self, entries: Sequence[str], peek: Callable[[str, int], bytes]) -> bool:
        """Whether this looks like the provider's archive.

        ``entries`` are relative paths; ``peek(path, n)`` returns the first ``n``
        bytes of one. Must not read whole files.
        """

    @abstractmethod
    def validate(self, manifest: ArchiveManifest) -> ArchiveManifest:
        """Return the manifest with ``detected_files`` filled, or raise ``UnsupportedFormat``."""

    @abstractmethod
    def enumerate_records(
        self, manifest: ArchiveManifest, checkpoint: Checkpoint | None = None
    ) -> Iterator[tuple[NormalizedRecord, Checkpoint]]:
        """Yield records in a stable order, each with the checkpoint that follows it.

        Resuming from a checkpoint never yields a record before it again.
        """

    @abstractmethod
    def capabilities(self) -> Capabilities:
        """What this adapter supports, for the provider registry."""
