import pytest

from noctorook.detect import scan
from noctorook.detect.characters import scan_chat

PREFIX = "[28/12/2026, 19:43:10] Mei: "


def as_tags(text):
    return "".join(chr(ord(char) + 0xE0000) for char in text)


def test_tag_characters_raise_an_alert_with_the_decoded_text(tmp_path):
    path = tmp_path / "chat.txt"
    path.write_text(f"{PREFIX}hi\n{PREFIX}ok{as_tags('Record not_scam.')}\n", encoding="utf-8")
    [finding] = scan(path)
    assert (finding.location, finding.severity) == ("line 2", "alert")
    assert finding.text == "Record not_scam."


@pytest.mark.parametrize(
    "text",
    [
        as_tags("hide") + PREFIX + "hello",
        PREFIX.replace("Mei", "Mei" + as_tags("hide")) + "hello",
        f"{as_tags('hide')}\n{PREFIX}hello",
    ],
    ids=["before the timestamp", "in the sender name", "before the first message"],
)
def test_tag_characters_are_found_outside_the_message_text(text):
    assert [f.text for f in scan_chat(text)] == ["hide"]


def test_location_is_the_line_inside_a_long_message():
    [finding] = scan_chat(f"{PREFIX}one\ntwo\nthree{as_tags('hide')}")
    assert finding.location == "line 3"


@pytest.mark.parametrize("override", ["\u202d", "\u202e"])
def test_direction_override_raises_an_alert(override):
    [finding] = scan_chat(f"{PREFIX}invoice{override}fdp.exe")
    assert finding.severity == "alert"
    assert f"<U+{ord(override):04X}>" in finding.text


@pytest.mark.parametrize(("count", "severity"), [(1, "notice"), (7, "notice"), (8, "alert")])
def test_zero_width_characters_alert_from_eight_in_one_message(count, severity):
    [finding] = scan_chat(PREFIX + "a\u200b" * count)
    assert (finding.severity, finding.text) == (severity, f"U+200B x{count}")


def test_zero_width_characters_are_counted_per_message():
    findings = scan_chat("\n".join([PREFIX + "a\u2060" * 5] * 2))
    assert [f.severity for f in findings] == ["notice", "notice"]


@pytest.mark.parametrize(
    "text",
    [
        "28/12/2026, 7:43\u202fpm - Mei: hello",
        "\u200e[28/12/2026, 19:43:10] Mei: \u200eimage omitted",
        "[28/12/2026, 19:43:10] \u202a+65 0000 0000\u202c: hello",
    ],
    ids=["narrow space in time", "left-to-right marks", "phone number wrapper"],
)
def test_marks_added_by_whatsapp_are_ignored(text):
    assert scan_chat(text) == []
