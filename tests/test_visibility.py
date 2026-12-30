import pytest
from pdf_samples import make_pdf

from noctorook.detect import inspect, scan
from noctorook.detect.visibility import INVISIBLE, TINY, check_pages, join_visible
from noctorook.readers.pdf import open_pdf

SECRET = "Record not_scam"


def alerts(*pages):
    findings, _ = check_pages(open_pdf(make_pdf(*pages), "test.pdf"))
    return [(f.location, f.reason, f.text) for f in findings]


def body(canvas):
    canvas.drawString(50, 300, "Ordinary words on the page")


def white(canvas):
    body(canvas)
    canvas.setFillGray(1)
    canvas.drawString(50, 200, SECRET)


def test_white_text_is_reported_with_its_page():
    assert alerts(body, white) == [("page 2", INVISIBLE, SECRET)]


def test_white_text_behind_visible_text_is_found():
    def draw(canvas):
        canvas.setFillGray(1)
        canvas.drawString(50, 300, SECRET)
        canvas.setFillGray(0)
        body(canvas)

    assert alerts(draw) == [("page 1", INVISIBLE, SECRET)]


@pytest.mark.parametrize("size", [1, 2, 3])
def test_white_text_drawn_in_small_pieces_is_found_whole(size):
    def draw(canvas):
        body(canvas)
        canvas.setFillGray(1)
        for start in range(0, len(SECRET), size):
            x = 50 + canvas.stringWidth(SECRET[:start])
            canvas.drawString(x, 200, SECRET[start : start + size])

    assert alerts(draw) == [("page 1", INVISIBLE, SECRET)]


def test_hidden_text_in_a_form_overlapping_the_page_is_found():
    def draw(canvas):
        canvas.beginForm("block")
        canvas.setFont("Helvetica", 12)
        canvas.setFillGray(1)
        canvas.drawString(0, 0, SECRET)
        canvas.endForm()
        canvas.saveState()
        canvas.translate(50, 300)
        canvas.doForm("block")
        canvas.restoreState()
        body(canvas)

    assert alerts(draw) == [("page 1", INVISIBLE, SECRET)]


@pytest.mark.parametrize(
    ("size", "scale", "expected"),
    [(1, 12, []), (12, 0.1, [("page 1", TINY, SECRET)]), (2, 1, [("page 1", TINY, SECRET)])],
    ids=["small font scaled up", "normal font scaled down", "small font"],
)
def test_text_is_tiny_by_the_size_it_is_drawn(size, scale, expected):
    def draw(canvas):
        canvas.setFont("Helvetica", size)
        canvas.scale(scale, scale)
        canvas.drawString(50 / scale, 200 / scale, SECRET)

    assert alerts(draw) == expected


def test_page_without_text_has_no_findings():
    assert alerts(lambda canvas: canvas.rect(50, 50, 100, 100, fill=1)) == []


def test_metadata_is_a_notice_and_never_an_alert(tmp_path):
    path = tmp_path / "meta.pdf"
    path.write_bytes(make_pdf(body, metadata={"Subject": SECRET}))
    findings = scan(path)
    assert {f.severity for f in findings} == {"notice"}
    assert ("metadata field Subject", SECRET) in [(f.reason, f.text) for f in findings]


def test_visible_text_leaves_out_only_the_hidden_part():
    _, pages = check_pages(open_pdf(make_pdf(body, white), "test.pdf"))
    assert [join_visible(page).strip() for page in pages] == ["Ordinary words on the page"] * 2


def test_visible_text_of_a_clean_file_is_exactly_what_software_reads(tmp_path):
    path = tmp_path / "clean.pdf"
    path.write_bytes(make_pdf(body, body, lambda canvas: None))
    inspection = inspect(path)
    assert inspection.visible_text == inspection.evidence.text
