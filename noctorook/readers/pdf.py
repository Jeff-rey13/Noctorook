"""Read text and metadata from PDFs."""

import hashlib
from pathlib import Path

import pypdfium2 as pdfium

from noctorook.models import Evidence


def load_pdf(path: Path) -> Evidence:
    data = path.read_bytes()
    document = open_pdf(data, path.name)
    pages = tuple(page.get_textpage().get_text_range().replace("\r\n", "\n") for page in document)
    return Evidence(
        path=str(path),
        sha256=hashlib.sha256(data).hexdigest(),
        kind="pdf",
        text="\n".join(pages),
        metadata=document.get_metadata_dict(skip_empty=True),
        pages=pages,
    )


def open_pdf(data: bytes, name: str) -> pdfium.PdfDocument:
    """Open from bytes, because opening by path keeps the file locked on Windows."""
    try:
        return pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        raise ValueError(f"{name} could not be opened as a PDF: {error}") from error
