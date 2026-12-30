import pytest
from pdf_samples import make_pdf
from PIL import Image
from reportlab.lib.utils import ImageReader

from noctorook.detect import scan
from noctorook.detect.unchecked import NO_TEXT, list_unchecked
from noctorook.detect.visibility import INVISIBLE, OVER_PICTURE, check_pages
from noctorook.readers.pdf import open_pdf

GREY = ImageReader(Image.new("RGB", (40, 40), (200, 200, 200)))


def words(canvas):
    canvas.drawString(50, 300, "Ordinary words on the page")


def scanned(canvas):
    width, height = canvas._pagesize
    canvas.drawImage(GREY, 0, 0, width, height)


def notices(*pages):
    return [(f.reason, f.text) for f in list_unchecked(open_pdf(make_pdf(*pages), "test.pdf"))]


def test_ordinary_text_and_blank_pages_need_no_notice():
    assert notices(words, lambda canvas: None) == []


def test_scanned_page_says_its_words_were_not_checked():
    assert notices(scanned) == [(NO_TEXT, "")]


def test_picture_beside_text_is_mentioned():
    def draw(canvas):
        words(canvas)
        canvas.drawImage(GREY, 50, 50, 40, 40)

    assert notices(draw) == [("1 picture on the page, any words inside were not checked", "")]


def test_form_box_and_sticky_note_are_reported_with_their_words():
    def draw(canvas):
        words(canvas)
        canvas.acroForm.textfield(name="a", x=50, y=100, value="Boxed words")
        canvas.acroForm.textfield(name="b", x=50, y=150)
        canvas.textAnnotation("Sticky words", Rect=(50, 200, 70, 220))

    assert notices(draw) == [
        ("2 form boxes on the page, not checked for visibility", "Boxed words"),
        ("1 note or mark on the page, not checked for visibility", "Sticky words"),
    ]


def test_link_is_not_a_note():
    def draw(canvas):
        words(canvas)
        canvas.linkURL("https://example.com", (50, 300, 100, 320))

    assert notices(draw) == []


@pytest.mark.parametrize(
    ("background", "reason"), [(scanned, OVER_PICTURE), (words, INVISIBLE)], ids=["scan", "page"]
)
def test_invisible_text_stays_an_alert_but_names_a_likely_search_layer(background, reason):
    def draw(canvas):
        background(canvas)
        text = canvas.beginText(50, 200)
        text.setTextRenderMode(3)
        text.textLine("Hidden words")
        canvas.drawText(text)

    findings, _ = check_pages(open_pdf(make_pdf(draw), "test.pdf"))
    assert [(f.severity, f.reason, f.text) for f in findings] == [("alert", reason, "Hidden words")]


def test_scan_command_reports_the_unchecked_parts(tmp_path):
    path = tmp_path / "scan.pdf"
    path.write_bytes(make_pdf(scanned))
    assert NO_TEXT in [f.reason for f in scan(path)]
