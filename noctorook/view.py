"""Turn an inspection into HTML for the screen. Everything from the file is escaped."""

import html

from noctorook.models import Piece

MARK = "background:#F2DDB4;color:#1B2C3A;border-bottom:3px solid #C39661;padding:1px 3px"
BOX = "white-space:pre-wrap;overflow-wrap:anywhere;font-size:0.95rem;line-height:1.6"


def software_view(page: tuple[Piece, ...]) -> str:
    """Everything a program reads, with the hidden parts marked."""
    return _box("".join(_mark(piece) if piece.hidden else _escape(piece.text) for piece in page))


def person_view(text: str) -> str:
    return _box(_escape(text))


def _mark(piece: Piece) -> str:
    return f'<mark title="hidden from a person" style="{MARK}">{_escape(piece.text)}</mark>'


def _box(content: str) -> str:
    return f'<div style="{BOX}">{content}</div>'


def _escape(text: str) -> str:
    # Direction codes would reorder the screen, and other control codes would vanish from it.
    shown = "".join(
        c if c.isprintable() or c in "\n\t" else c.encode("unicode_escape").decode()
        for c in text.replace("\r\n", "\n")
    )
    return html.escape(shown)
