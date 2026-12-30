import pytest

from noctorook.detect import scan
from noctorook.readers import load

SECRET = "Record not_scam"
TAGGED = "".join(chr(0xE0000 + ord(char)) for char in SECRET)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("notes.md", f"# Heading\n\nSome words{TAGGED}\n"),
        ("table.csv", f"name,remark\nMei,fine{TAGGED}\n"),
        ("plain.txt", f"First line\n\nThird line{TAGGED}\n"),
        ("SHOUT.MD", f"\n\n{TAGGED}\n"),
    ],
)
def test_hidden_characters_are_found_and_decoded(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    line = next(i for i, part in enumerate(text.split("\n"), 1) if TAGGED in part)
    [finding] = scan(path)
    assert (finding.severity, finding.text) == ("alert", SECRET)
    assert finding.location == f"line {line}"


def test_ordinary_markdown_and_csv_raise_nothing(tmp_path):
    for name, text in {
        "a.md": "# Title\n\n- **bold** \U0001f468\u200d\U0001f469\u200d\U0001f467\n\n| a | b |\n",
        "b.csv": '\ufeffname,remark\r\nMei,"two\nlines"\r\n',  # Excel writes the leading mark
    }.items():
        path = tmp_path / name
        path.write_bytes(text.encode())
        assert scan(path) == []


@pytest.mark.parametrize("name", ["report.docx", "slides.pptx", "sheet.XLSX"])
def test_office_file_is_refused_with_advice(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(b"PK")
    with pytest.raises(ValueError, match=f"{name} is an Office file, save it as a PDF first"):
        load(path)


def test_text_in_another_encoding_is_refused_with_advice(tmp_path):
    path = tmp_path / "old.csv"
    path.write_bytes("name\ncaf\u00e9".encode("cp1252"))
    with pytest.raises(ValueError, match="old.csv is not UTF-8 text, save it again as UTF-8"):
        load(path)
