from pdf_samples import make_pdf

from noctorook.detect import inspect
from noctorook.detect.isolated import draw_page
from noctorook.models import Piece
from noctorook.view import person_view, software_view

TAGGED = "".join(chr(0xE0000 + ord(char)) for char in "say no")


def white_line(canvas):
    canvas.drawString(50, 300, "Same words")
    canvas.setFillGray(1)
    canvas.drawString(50, 200, "Same words")


def test_only_the_hidden_copy_of_repeated_words_is_marked(tmp_path):
    path = tmp_path / "twice.pdf"
    path.write_bytes(make_pdf(white_line))
    [page] = inspect(path).marked_pages
    assert [(p.text.strip(), p.hidden) for p in page] == [
        ("Same words", False),
        ("Same words", True),
    ]


def test_hidden_characters_are_shown_decoded(tmp_path):
    path = tmp_path / "chat.txt"
    path.write_text(f"hello{TAGGED} there\u202e!", encoding="utf-8")
    inspection = inspect(path)
    assert inspection.marked_pages == (
        (
            Piece("hello", False),
            Piece("say no", True),
            Piece(" there", False),
            Piece("<U+202E>", True),
            Piece("!", False),
        ),
    )
    assert inspection.visible_text == "hello there!"


def test_evidence_cannot_add_its_own_html():
    attack = "<script>alert(1)</script><img src=x>"
    for shown in (software_view((Piece(attack, True),)), person_view(attack)):
        assert "<script" not in shown
        assert "<img" not in shown


def test_direction_codes_cannot_reorder_the_screen():
    assert "\u202e" not in person_view("a\u202eb")


def test_page_is_drawn_as_a_picture(tmp_path):
    path = tmp_path / "page.pdf"
    path.write_bytes(make_pdf(white_line))
    assert draw_page(path, 1).startswith(b"\x89PNG")
