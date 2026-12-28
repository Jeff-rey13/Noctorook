"""Build small PDFs for the tests."""

import io

from reportlab.pdfgen.canvas import Canvas

PAGE = (400, 400)


def make_pdf(*pages, metadata=None):
    """Each page is a function that draws on a canvas."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=PAGE)
    for draw in pages:
        canvas.setFont("Helvetica", 12)
        draw(canvas)
        canvas.showPage()
    for field, value in (metadata or {}).items():
        getattr(canvas, f"set{field}")(value)
    canvas.save()
    return buffer.getvalue()
