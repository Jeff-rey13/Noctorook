import hashlib

import pytest
from pdf_samples import make_pdf

from noctorook.readers import load


def test_pdf_text_is_read_page_by_page(tmp_path):
    path = tmp_path / "two.pdf"
    path.write_bytes(
        make_pdf(
            lambda c: c.drawString(50, 300, "First page"),
            lambda c: c.drawString(50, 300, "Second page"),
        )
    )
    evidence = load(path)
    assert evidence.kind == "pdf"
    assert evidence.pages == ("First page", "Second page")
    assert evidence.text == "First page\nSecond page"
    assert evidence.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


def test_pdf_metadata_is_read(tmp_path):
    path = tmp_path / "meta.pdf"
    path.write_bytes(make_pdf(lambda c: None, metadata={"Subject": "Planted words"}))
    assert load(path).metadata["Subject"] == "Planted words"


def test_file_that_is_not_a_pdf_is_refused(tmp_path):
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"hello")
    with pytest.raises(ValueError, match="fake.pdf could not be opened as a PDF"):
        load(path)
