import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent


def upload(name, data):
    app = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    return app.file_uploader[0].set_value((name, data, "application/octet-stream")).run()


def headings(app):
    return [part.value for part in app.subheader]


def test_hidden_text_is_marked_in_the_text_of_the_page():
    app = upload("sample.pdf", (ROOT / "tests" / "fixtures" / "sample.pdf").read_bytes())
    assert not app.exception
    [text] = [box for box in app.expander if box.label.startswith("All the text")]
    assert "<mark" in text.get("html")[0].proto.body


def test_clean_file_is_shown_both_ways():
    app = upload("a.txt", b"hello")
    assert headings(app)[1:] == ["What a person sees", "What software reads"]


def test_broken_file_gives_a_message_not_a_crash():
    app = upload("broken.pdf", b"not a pdf")
    assert not app.exception
    assert "This file was not checked." in app.error[0].value


def test_finding_comes_before_the_page():
    app = upload("sample.pdf", (ROOT / "tests" / "fixtures" / "sample.pdf").read_bytes())
    assert headings(app)[0] == "I found text a person cannot see. Please review it."


def test_clean_file_is_never_called_safe():
    app = upload("chat.txt", b"[28/12/2026, 19:43:10] Mei: hello")
    assert "That does not prove the file is safe." in headings(app)[0]


def test_welcome_goes_away_once_a_file_is_chosen():
    empty = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    assert headings(empty) == ["Give me a file to inspect."]
    assert "Give me a file to inspect." not in headings(upload("a.txt", b"hello"))


def test_results_page_shows_every_model_without_ranking_them():
    script = "import app\napp.show_results()"
    app = AppTest.from_string(script, default_timeout=30).run()
    models = json.loads((ROOT / "results" / "models.json").read_text(encoding="utf-8"))["models"]
    assert not app.exception
    assert [tab.label for tab in app.tabs] == [entry["model"] for entry in models]


def test_scan_animation_plays_once_and_then_gets_out_of_the_way():
    app = upload("a.txt", b"hello")
    assert "Comparing what you see with what software reads" not in headings(app)
    before = app.session_state["scanned"]
    assert not app.run().exception
    assert app.session_state["scanned"] == before
