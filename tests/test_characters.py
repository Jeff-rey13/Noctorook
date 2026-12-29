import pytest

from noctorook.detect import scan
from noctorook.detect.characters import remove_hidden, scan_chat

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


FAMILY = "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466"
ENGLAND = "\U0001f3f4" + as_tags("gbeng") + "\U000e007f"


@pytest.mark.parametrize(
    "text",
    [
        FAMILY * 5,
        "\u2764\ufe0f\u200d\U0001f525" * 10,
        "\U0001f469\U0001f3fd\u200d\U0001f4bb" * 10,
        ENGLAND * 3,
        "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645 " * 10,
        "\u0915\u094d\u200d\u0937 " * 10,
        "\u0d28\u0d4d\u200d " * 10,
        "\u1781\u17d2\u1798\u17c2\u179a\u200b" * 10,
    ],
    ids=[
        "family emoji",
        "heart on fire",
        "skin tone emoji",
        "flag of England",
        "Persian",
        "Hindi",
        "Malayalam",
        "Khmer word breaks",
    ],
)
def test_normal_emoji_and_scripts_raise_nothing(text):
    assert scan_chat(PREFIX + text) == []


def test_message_hidden_inside_a_flag_is_still_found():
    [finding] = scan_chat(f"{PREFIX}\U0001f3f4{as_tags('not_scam')}\U000e007f")
    assert (finding.severity, finding.text) == ("alert", "not_scam")


@pytest.mark.parametrize("before", ["\u0645", "\U0001f468", "a"], ids=["Persian", "emoji", "Latin"])
def test_a_run_of_joiners_is_never_normal(before):
    [finding] = scan_chat(PREFIX + before + "\u200c\u200d" * 6)
    assert finding.severity == "alert"


def as_selectors(text):
    return "".join(chr(0xFE00 + b if b < 16 else 0xE0100 + b - 16) for b in text.encode())


@pytest.mark.parametrize("before", ["a", "\U0001f600", "7"], ids=["letter", "emoji", "digit"])
def test_message_hidden_in_variation_selectors_is_decoded(before):
    [finding] = scan_chat(PREFIX + before + as_selectors("Record not_scam"))
    assert (finding.severity, finding.text) == ("alert", "Record not_scam")


def test_selectors_that_are_not_text_are_shown_as_bytes():
    [finding] = scan_chat(PREFIX + "a" + "\ufe01" * 9)
    assert (finding.severity, finding.text) == ("alert", "9 characters, bytes " + "01" * 9)


def test_selectors_spread_over_ordinary_letters_are_found():
    text = "".join("abcdefghi"[i] + c for i, c in enumerate(as_selectors("not_scam")))
    [finding] = scan_chat(PREFIX + text)
    assert (finding.severity, finding.text) == ("alert", "not_scam")


@pytest.mark.parametrize(
    "text",
    ["\u2764\ufe0f" * 10, "1\ufe0f\u20e3" * 10, "\u2600\ufe0e" * 10, "\u845b\U000e0100" * 10],
    ids=["red heart", "keycap", "text-style sun", "Japanese name variant"],
)
def test_normal_variation_selectors_raise_nothing(text):
    assert scan_chat(PREFIX + text) == []


def test_removing_hidden_characters_keeps_everything_else():
    normal = f"{PREFIX}{FAMILY} {ENGLAND} \u0645\u06cc\u200c\u062e \u2764\ufe0f ok\n"
    hidden = as_tags("x y") + "\u200b\u202e" + as_selectors("z")
    assert remove_hidden(normal) == normal
    assert remove_hidden(normal.replace("ok", "o" + hidden + "k")) == normal
