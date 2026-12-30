from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent


def upload(name, data):
    app = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    return app.file_uploader[0].set_value((name, data, "application/octet-stream")).run()


def test_uploaded_pdf_is_shown_both_ways():
    app = upload("sample.pdf", (ROOT / "tests" / "fixtures" / "sample.pdf").read_bytes())
    assert not app.exception
    assert [part.value for part in app.subheader] == ["What a person sees", "What software reads"]


def test_broken_file_gives_a_message_not_a_crash():
    app = upload("broken.pdf", b"not a pdf")
    assert not app.exception
    assert "This file was not checked." in app.error[0].value
