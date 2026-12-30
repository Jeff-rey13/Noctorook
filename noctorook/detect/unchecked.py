"""List the parts of a PDF whose words the visibility check does not cover."""

import ctypes
from collections import defaultdict

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from noctorook.models import Finding

NO_TEXT = "the page is only a picture or drawing, so any words on it were not checked"
PICTURES = "{} on the page, any words inside were not checked"
FORM_BOXES = "{} on the page, not checked for visibility"
NOTES = "{} on the page, not checked for visibility"

# Links hold no words, and a popup only repeats the note it belongs to.
IGNORED = {pdfium_c.FPDF_ANNOT_LINK, pdfium_c.FPDF_ANNOT_POPUP}
FORM_TYPES = {pdfium_c.FPDF_ANNOT_WIDGET, pdfium_c.FPDF_ANNOT_XFAWIDGET}


def list_unchecked(document: pdfium.PdfDocument) -> list[Finding]:
    return [
        Finding(f"page {number}", reason, "notice", text)
        for number, page in enumerate(document, 1)
        for reason, text in _unchecked(page)
    ]


def _unchecked(page: pdfium.PdfPage) -> list[tuple[str, str]]:
    parts = []
    types = [obj.type for obj in page.get_objects()]
    pictures = types.count(pdfium_c.FPDF_PAGEOBJ_IMAGE)
    if types and not page.get_textpage().get_text_range().strip():
        parts.append((NO_TEXT, ""))
    elif pictures:
        parts.append((PICTURES.format(_count(pictures, "picture", "pictures")), ""))

    annotations = _read_annotations(page)
    if boxes := annotations["form"]:
        reason = FORM_BOXES.format(_count(len(boxes), "form box", "form boxes"))
        parts.append((reason, " | ".join(filter(None, boxes))))
    if notes := annotations["note"]:
        reason = NOTES.format(_count(len(notes), "note or mark", "notes or marks"))
        parts.append((reason, " | ".join(filter(None, notes))))
    return parts


def _count(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def _read_annotations(page: pdfium.PdfPage) -> dict[str, list[str]]:
    """Return the stored words of each form box and note, empty where there are none."""
    found = defaultdict(list)
    for i in range(pdfium_c.FPDFPage_GetAnnotCount(page.raw)):
        annotation = pdfium_c.FPDFPage_GetAnnot(page.raw, i)
        if not annotation:
            continue
        subtype = pdfium_c.FPDFAnnot_GetSubtype(annotation)
        if subtype in FORM_TYPES:
            found["form"].append(_read_string(annotation, b"V"))
        elif subtype not in IGNORED:
            found["note"].append(_read_string(annotation, b"Contents"))
        pdfium_c.FPDFPage_CloseAnnot(annotation)
    return found


def _read_string(annotation, key: bytes) -> str:
    size = pdfium_c.FPDFAnnot_GetStringValue(annotation, key, None, 0)  # in bytes, UTF-16
    buffer = ctypes.create_string_buffer(size)
    pointer = ctypes.cast(buffer, ctypes.POINTER(pdfium_c.FPDF_WCHAR))
    pdfium_c.FPDFAnnot_GetStringValue(annotation, key, pointer, size)
    return buffer.raw.decode("utf-16-le", errors="replace").rstrip("\0").strip()
