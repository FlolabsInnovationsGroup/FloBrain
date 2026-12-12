
import io
import logging
import zipfile
from pathlib import Path

from celery import shared_task
from django.core.files.storage import default_storage

logger = logging.getLogger(__name__)

MAX_EXTRACTED_TEXT_LENGTH = 50_000
MAX_DOCUMENT_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_DOCX_UNCOMPRESSED_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_DOCX_COMPRESSION_RATIO = 100


class DocumentExtractionError(Exception):
    """Raised when document text cannot be extracted safely."""


def _get_extension(filename):
    return Path(filename).suffix.lower()


def _validate_pdf(content):
    if not content.startswith(b"%PDF-"):
        raise DocumentExtractionError(
            "The uploaded file is not a valid PDF."
        )


def _validate_docx(content):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()

            required_files = {
                "[Content_Types].xml",
                "word/document.xml",
            }

            if not required_files.issubset(set(names)):
                raise DocumentExtractionError(
                    "The uploaded file is not a valid DOCX document."
                )

            total_uncompressed_size = 0

            for item in archive.infolist():
                if item.flag_bits & 0x1:
                    raise DocumentExtractionError(
                        "Encrypted DOCX files are not supported."
                    )

                total_uncompressed_size += item.file_size

                if total_uncompressed_size > MAX_DOCX_UNCOMPRESSED_SIZE:
                    raise DocumentExtractionError(
                        "DOCX archive exceeds the allowed size."
                    )

                if item.file_size > 0:
                    if item.compress_size == 0:
                        raise DocumentExtractionError(
                            "Invalid DOCX compression data."
                        )

                    ratio = item.file_size / item.compress_size

                    if ratio > MAX_DOCX_COMPRESSION_RATIO:
                        raise DocumentExtractionError(
                            "DOCX compression ratio exceeds the allowed limit."
                        )

    except zipfile.BadZipFile as exc:
        raise DocumentExtractionError(
            "The uploaded file is not a valid DOCX archive."
        ) from exc


def _extract_pdf(content):
    from pypdf import PdfReader

    _validate_pdf(content)

    try:
        reader = PdfReader(io.BytesIO(content), strict=True)

        if reader.is_encrypted:
            raise DocumentExtractionError(
                "Encrypted PDF files are not supported."
            )

        extracted_pages = []
        total_length = 0

        for page in reader.pages:
            page_text = page.extract_text() or ""
            remaining = MAX_EXTRACTED_TEXT_LENGTH - total_length

            if remaining <= 0:
                break

            extracted_pages.append(page_text[:remaining])
            total_length += min(len(page_text), remaining)

        return "\n".join(extracted_pages)

    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError(
            "Unable to read the PDF document."
        ) from exc


def _extract_docx(content):
    from docx import Document

    _validate_docx(content)

    try:
        document = Document(io.BytesIO(content))
        paragraphs = []
        total_length = 0

        for paragraph in document.paragraphs:
            remaining = MAX_EXTRACTED_TEXT_LENGTH - total_length

            if remaining <= 0:
                break

            paragraph_text = paragraph.text[:remaining]
            paragraphs.append(paragraph_text)
            total_length += len(paragraph_text)

        return "\n".join(paragraphs)

    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError(
            "Unable to read the DOCX document."
        ) from exc


def _extract_txt(content):
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentExtractionError(
            "TXT files must use UTF-8 encoding."
        ) from exc


def _extract_text(content, filename):
    extension = _get_extension(filename)

    if extension == ".pdf":
        return _extract_pdf(content)

    if extension == ".docx":
        return _extract_docx(content)

    if extension == ".txt":
        return _extract_txt(content)

    raise DocumentExtractionError(
        "Only PDF, DOCX, and TXT files are supported."
    )


@shared_task(
    bind=True,
    name="docs.tasks.extract_attachment_text",
    max_retries=0,
    time_limit=60,
    soft_time_limit=50,
)
def extract_attachment_text(self, attachment_id):
    """Extract and cache text from a DocumentAttachment."""
    from docs.models import DocumentAttachment

    try:
        attachment = DocumentAttachment.objects.get(pk=attachment_id)
    except DocumentAttachment.DoesNotExist:
        logger.warning(
            "Document attachment %s does not exist.",
            attachment_id,
        )
        return {"success": False, "error": "Attachment not found."}

    if attachment.extracted_text:
        return {
            "success": True,
            "attachment_id": attachment.id,
            "cached": True,
        }

    if not attachment.file:
        return {
            "success": False,
            "error": "Attachment has no file.",
        }

    try:
        if attachment.file.size > MAX_DOCUMENT_SIZE:
            return {
                "success": False,
                "error": "Document exceeds the 20 MB limit.",
            }

        with default_storage.open(attachment.file.name, "rb") as file_obj:
            content = file_obj.read(MAX_DOCUMENT_SIZE + 1)

        if len(content) > MAX_DOCUMENT_SIZE:
            return {
                "success": False,
                "error": "Document exceeds the 20 MB limit.",
            }

        extracted_text = _extract_text(content, attachment.file.name)
        extracted_text = extracted_text[:MAX_EXTRACTED_TEXT_LENGTH].strip()

        if not extracted_text:
            return {
                "success": False,
                "error": "No readable text found in document.",
            }

        attachment.extracted_text = extracted_text
        attachment.save(update_fields=["extracted_text"])

        return {
            "success": True,
            "attachment_id": attachment.id,
            "cached": False,
            "characters": len(extracted_text),
        }

    except DocumentExtractionError as exc:
        logger.warning(
            "Document extraction rejected for attachment %s: %s",
            attachment_id,
            exc,
        )
        return {"success": False, "error": str(exc)}

    except Exception:
        logger.exception(
            "Document extraction failed for attachment %s.",
            attachment_id,
        )
        return {
            "success": False,
            "error": "Unable to extract document text.",
        }
