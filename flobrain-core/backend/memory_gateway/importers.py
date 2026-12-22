"""
Turn pasted text and uploaded files into memory items ("How text becomes items"
in flobrain-mcp/docs/backend-contract.md). Pure functions: nothing here touches
the database, and nothing is ever written to disk.
"""
import codecs
import io
import json
import re
import zipfile
import zlib
from dataclasses import dataclass, field
from itertools import islice
from typing import Any, Iterator, List, Optional, Tuple

from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.files.uploadhandler import FileUploadHandler

from flobrain.sanitize import clean_text
from memory.serializers import MAX_CONTENT_CHARS

MAX_PARSED_ITEMS = 500
MIN_ITEM_CHARS = 3
MAX_SECTION_CHARS = 255
MAX_ZIP_ENTRIES = 200
MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_REPORTED_NAME_CHARS = 200
# Saving costs time per character, so one upload may not bring more text than this.
MAX_PARSED_CHARS = 1_000_000
# Lines of text, or values of JSON. Each costs far more memory and time than its bytes, and a
# 20 KB zip can hold millions of them.
MAX_PARSED_PIECES = 500_000

TEXT_EXTENSIONS = (".txt", ".md")
READ_EXTENSIONS = TEXT_EXTENSIONS + (".json",)
UPLOAD_EXTENSIONS = READ_EXTENSIONS + (".zip",)
ARCHIVE_EXTENSIONS = (".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar")

# Python reads the whole zip directory before the entry count can be checked, so
# refuse absurd directories first. Every directory record starts with this
# signature; stored nested zips contain it too, hence the generous margin.
_ZIP_DIRECTORY_SIGNATURE = b"PK\x01\x02"
_ZIP_DIRECTORY_GUARD = 5000

_LINE_BREAK = re.compile(r"\r\n|\r|\n")
# "1." "1)" "-" "*" or a bullet, then a space (or nothing else on the line).
# At most three digits, so that a wrapped line starting with a year is not an entry.
_ENTRY = re.compile(r"\s*(?:[0-9]{1,3}[.)]|[-*\u2022])(?:\s+|$)")
_HEADING = re.compile(r" {0,3}#{1,6}(?:\s+|$)")
_EMPHASIS = ("***", "___", "**", "__", "*", "_")
_CONTENT_KEYS = ("content", "text", "memory")
_CHAT_KEYS = ("mapping", "chat_messages", "messages")


class ImportFileError(Exception):
    """The upload can't be read. The message is safe to show and holds no user text."""


@dataclass
class ParsedItem:
    data: Any
    section: Optional[str] = None


@dataclass
class ParsedUpload:
    items: List[ParsedItem] = field(default_factory=list)
    truncated: bool = False
    files: List[dict] = field(default_factory=list)
    skipped: List[dict] = field(default_factory=list)
    chars: int = 0
    pieces: int = 0

    @property
    def full(self) -> bool:
        return len(self.items) >= MAX_PARSED_ITEMS or self.chars >= MAX_PARSED_CHARS

    def add(self, items: List[ParsedItem]) -> int:
        """Take items until the text limit is reached; how many were taken."""
        for count, item in enumerate(items):
            content = item.data.get("content") if isinstance(item.data, dict) else None
            # A longer item is rejected later and costs nothing.
            size = len(content) if isinstance(content, str) and len(content) <= MAX_CONTENT_CHARS else 0
            if self.chars + size > MAX_PARSED_CHARS:
                self.chars, self.truncated = MAX_PARSED_CHARS, True
                return count
            self.chars += size
            self.items.append(item)
        return len(items)

    def skip(self, name: str, reason: str) -> None:
        self.skipped.append({"name": name, "reason": reason})


# --- Text -------------------------------------------------------------------


def _strip_emphasis(text: str) -> str:
    """Remove markers that wrap the whole text; "**A** and **B**" is left alone."""
    stripped = True
    while stripped:
        stripped = False
        for marker in _EMPHASIS:
            size = len(marker)
            if len(text) > 2 * size and text.startswith(marker) and text.endswith(marker):
                inner = text[size:-size]
                if marker not in inner:
                    text = inner.strip()
                    stripped = True
                    break
    return text


def _is_fence(line: str) -> bool:
    text = line.strip()
    return text.startswith(("```", "~~~")) and text[0] not in text.lstrip(text[0])


def _is_rule(line: str) -> bool:
    text = "".join(line.split())
    return len(text) >= 3 and text[0] in "-*_" and text == text[0] * len(text)


def _split_items(lines: List[str], by_entry: bool) -> Iterator[ParsedItem]:
    """List entries if ``by_entry``, otherwise paragraphs."""
    section: Optional[str] = None
    current: Optional[List[str]] = None

    def finish():
        content = _strip_emphasis("\n".join(current or []).strip())
        if len(content) >= MIN_ITEM_CHARS:
            yield ParsedItem({"content": content}, section)

    for line in lines:
        if _is_fence(line):
            continue
        if _is_rule(line):
            line = ""
        heading = _HEADING.match(line)
        if heading:
            yield from finish()
            current = None
            title = _strip_emphasis(line[heading.end():].strip().rstrip("#").strip())
            section = title[:MAX_SECTION_CHARS] or None
            continue
        text = line.strip()
        if by_entry:
            entry = _ENTRY.match(line)
            if entry:
                yield from finish()
                current = [line[entry.end():].strip()]
            elif text and current is not None:
                current.append(text)
        elif text:
            if current is None:
                current = []
            current.append(text)
        else:
            yield from finish()
            current = None
    yield from finish()


def parse_text(text: str, limit: int = MAX_PARSED_ITEMS) -> Tuple[List[ParsedItem], bool]:
    """Return (items, truncated)."""
    lines = _LINE_BREAK.split(text)
    by_entry = any(_ENTRY.match(line) and not _is_rule(line) for line in lines)
    found = list(islice(_split_items(lines, by_entry), limit + 1))
    return found[:limit], len(found) > limit


# --- JSON -------------------------------------------------------------------


def json_pieces(data: bytes) -> int:
    """At least the number of values in JSON text, found without parsing it."""
    return data.count(b"[") + data.count(b"{") + data.count(b",")


def _is_conversation(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and any(isinstance(value.get(key), (list, dict)) for key in _CHAT_KEYS)
        and _content_of(value) is None
    )


def is_chat_history(value: Any) -> bool:
    """An account data export: one conversation, or a list of them."""
    if isinstance(value, dict) and isinstance(value.get("conversations"), list):
        value = value["conversations"]
    if isinstance(value, list):
        return any(_is_conversation(entry) for entry in value)
    return _is_conversation(value)


def _content_of(entry: dict) -> Any:
    return next((entry[key] for key in _CONTENT_KEYS if entry.get(key) is not None), None)


def _json_item(entry: Any) -> ParsedItem:
    if isinstance(entry, str):
        return ParsedItem({"content": entry})
    if isinstance(entry, dict):
        data = {key: entry[key] for key in ("title", "type", "importance") if key in entry}
        data["content"] = _content_of(entry)
        return ParsedItem(data)
    return ParsedItem(entry)


def parse_json(value: Any, limit: int = MAX_PARSED_ITEMS) -> Optional[Tuple[List[ParsedItem], bool]]:
    """Return (items, truncated), or None when the shape holds no memories."""
    if isinstance(value, dict):
        value = value.get("memories")
    if not isinstance(value, list):
        return None
    if not any(
        isinstance(entry, str) or (isinstance(entry, dict) and _content_of(entry) is not None)
        for entry in value
    ):
        return None
    return [_json_item(entry) for entry in value[:limit]], len(value) > limit


# --- Files ------------------------------------------------------------------


def _decode(data: bytes) -> str:
    """UTF-8, or UTF-16 with a byte order mark. Anything else is refused, not guessed."""
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    try:
        text = data.decode("utf-16" if utf16 else "utf-8-sig")
    except UnicodeDecodeError:
        text = "\x00"
    if "\x00" in text:
        raise ImportFileError("The file is not UTF-8 text.")
    return text


def _extension(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot >= 0 else ""


def display_name(name: str) -> str:
    """A file name for the report only: no path tricks, markup or control characters."""
    # Cut first: clean_text is slow on long hostile text, and a zip can hold 200 names of 64 KB.
    name = clean_text(name[-5 * MAX_REPORTED_NAME_CHARS:], multiline=False)
    parts = [p for p in re.split(r"[\\/]+", name) if p not in ("", ".", "..")]
    return "/".join(parts)[-MAX_REPORTED_NAME_CHARS:] or "unnamed"


def _add_file(result: ParsedUpload, name: str, extension: str, data: bytes) -> None:
    """Parse one text or JSON file into ``result``. Raises ImportFileError if unreadable."""
    remaining = MAX_PARSED_ITEMS - len(result.items)
    if extension in TEXT_EXTENSIONS:
        result.pieces += data.count(b"\n") + data.count(b"\r")
    else:
        result.pieces += json_pieces(data)
    if result.pieces > MAX_PARSED_PIECES:
        raise ImportFileError("The upload has too many lines or values.")
    text = _decode(data)
    if extension in TEXT_EXTENSIONS:
        parsed = parse_text(text, remaining)
    else:
        try:
            value = json.loads(text)
        except (ValueError, RecursionError):
            raise ImportFileError("The file is not valid JSON.") from None
        if is_chat_history(value):
            result.skip(name, "Chat history is not imported. Conversations are not memories.")
            return
        parsed = parse_json(value, remaining)
        if parsed is None:
            result.skip(name, "No memories were found in this file.")
            return
    items, truncated = parsed
    result.truncated = result.truncated or truncated
    result.files.append({"name": name, "items": result.add(items)})


def _entry_skip_reason(info: zipfile.ZipInfo, extension: str) -> Optional[str]:
    base = re.split(r"[\\/]", info.filename)[-1]
    if "__MACOSX" in info.filename or base.startswith("."):
        return "System or hidden file."
    if extension in ARCHIVE_EXTENSIONS:
        return "Nested archives are not read."
    if extension not in READ_EXTENSIONS:
        return "This file type is not read."
    if info.flag_bits & 0x1:
        return "Password-protected files can't be read."
    # bz2 and lzma can't be decompressed in bounded steps by the zipfile module.
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        return "This compression method is not supported."
    return None


_ZIP_ERRORS = (
    zipfile.BadZipFile, zlib.error, ValueError, EOFError, OSError, RuntimeError, NotImplementedError,
)


def _read_zip(data: bytes) -> ParsedUpload:
    result = ParsedUpload()
    too_many = ImportFileError(f"The zip has more than {MAX_ZIP_ENTRIES} entries.")
    too_big = ImportFileError(
        f"The zip holds more than {MAX_ZIP_BYTES // (1024 * 1024)} MB of uncompressed data."
    )
    if data.count(_ZIP_DIRECTORY_SIGNATURE) > _ZIP_DIRECTORY_GUARD:
        raise too_many
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except _ZIP_ERRORS:
        raise ImportFileError("The file is not a readable zip.") from None

    with archive:
        entries = archive.infolist()
        if len(entries) > MAX_ZIP_ENTRIES:
            raise too_many
        if sum(info.file_size for info in entries) > MAX_ZIP_BYTES:
            raise too_big
        budget = MAX_ZIP_BYTES
        for info in entries:
            if info.is_dir():
                continue
            name, extension = display_name(info.filename), _extension(info.filename)
            reason = _entry_skip_reason(info, extension)
            if reason is None and result.full:
                result.truncated = True
                reason = f"The limit of {MAX_PARSED_ITEMS} items or {MAX_PARSED_CHARS:,} characters was reached."
            if reason:
                result.skip(name, reason)
                continue
            try:
                # The declared sizes above can lie, so the real bytes are bounded too.
                with archive.open(info) as entry:
                    content = entry.read(budget + 1)
            except _ZIP_ERRORS:
                result.skip(name, "The file is damaged.")
                continue
            budget -= len(content)
            if budget < 0:
                raise too_big
            try:
                _add_file(result, name, extension, content)
            except ImportFileError as error:
                result.skip(name, str(error))
    return result


def read_upload(name: str, data: bytes) -> ParsedUpload:
    """Parse an uploaded .txt, .md, .json or .zip. Raises ImportFileError if it can't be read."""
    extension = _extension(name)
    if extension not in UPLOAD_EXTENSIONS:
        raise ImportFileError("Upload a .txt, .md, .json or .zip file.")
    if extension == ".zip":
        return _read_zip(data)
    result = ParsedUpload()
    _add_file(result, display_name(name), extension, data)
    return result


class MemoryOnlyUploadHandler(FileUploadHandler):
    """Keep an upload in memory and stop storing it past ``max_bytes``.

    Django's default handlers write anything over 2.5 MB to a temporary file.
    """

    def __init__(self, request, max_bytes: int):
        super().__init__(request)
        self.max_bytes = max_bytes
        self.received = 0
        self.too_large = False
        self._buffer = io.BytesIO()

    def new_file(self, *args, **kwargs):
        super().new_file(*args, **kwargs)
        self._buffer = io.BytesIO()

    def receive_data_chunk(self, raw_data, start):
        self.received += len(raw_data)
        if self.received > self.max_bytes:
            self.too_large = True
            self._buffer = io.BytesIO()
        else:
            self._buffer.write(raw_data)
        return None

    def file_complete(self, file_size):
        self._buffer.seek(0)
        return InMemoryUploadedFile(
            file=self._buffer,
            field_name=self.field_name,
            name=self.file_name,
            content_type=self.content_type,
            size=file_size,
            charset=self.charset,
            content_type_extra=self.content_type_extra,
        )
