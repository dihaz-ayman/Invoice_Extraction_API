import logging
from io import BytesIO
from pathlib import Path
from threading import Lock

from docling.datamodel.base_models import ConversionStatus, DocumentStream
from docling.document_converter import DocumentConverter
from fastapi import HTTPException

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}

# Loaded once: creating a converter per request would reload the models.
converter = DocumentConverter()
converter_lock = Lock()


def _extract_with_docling(filename: str, data: bytes) -> str:
    """OCR + layout + table recognition. Tables come back as Markdown."""
    try:
        source = DocumentStream(name=filename, stream=BytesIO(data))
        with converter_lock:
            result = converter.convert(source)
    except Exception:
        logger.exception("Document conversion failed")
        raise HTTPException(status_code=422, detail="Invalid or unreadable document.")

    # A partially read invoice could silently drop line items, so reject it.
    if result.status != ConversionStatus.SUCCESS:
        logger.error("Incomplete conversion: %s", result.errors)
        raise HTTPException(status_code=422, detail="Document could not be fully read.")

    document = result.document
    pages = []
    for page_number in sorted(document.pages):
        text = document.export_to_markdown(page_no=page_number).strip()
        if text:
            pages.append(f"--- PAGE {page_number} ---\n{text}")

    return "\n\n".join(pages)


def txt_extraction(input_file) -> str:
    logger.info("Trying to extract text...")

    filename = input_file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in IMAGE_EXTENSIONS | {".pdf", ".txt"}:
        raise HTTPException(status_code=415, detail="File format unsupported.")

    try:
        data = input_file.file.read()
    except Exception:
        logger.exception("Unable to read upload")
        raise HTTPException(status_code=400, detail="Unable to read the file.")

    if extension == ".txt":
        try:
            file_text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="The txt file must be UTF-8.")
    else:
        file_text = _extract_with_docling(filename, data)

    if not file_text.strip():
        raise HTTPException(status_code=422, detail="No text found in the document.")

    logger.info("Text extracted correctly.")
    return file_text