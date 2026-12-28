import hashlib

import pytest

from noctorook.readers import load
from noctorook.readers.chat import parse_chat


@pytest.mark.parametrize(
    ("line", "timestamp"),
    [
        ("[28/12/2026, 19:43:10] Mei: hello", "28/12/2026, 19:43:10"),
        ("28/12/2026, 7:43 pm - Mei: hello", "28/12/2026, 7:43 pm"),
        ("28/12/2026, 7:43\u202fpm - Mei: hello", "28/12/2026, 7:43\u202fpm"),
        ("\u200e[28/12/2026, 19:43:10] Mei: hello", "28/12/2026, 19:43:10"),
    ],
)
def test_both_export_styles_are_read(line, timestamp):
    [message] = parse_chat(line)
    assert (message.timestamp, message.sender, message.text) == (timestamp, "Mei", "hello")


def test_line_without_timestamp_belongs_to_the_message_above():
    first, second = parse_chat(
        "[28/12/2026, 19:43:10] Mei: hello\nstill me\n[28/12/2026, 19:44:00] Tan: hi"
    )
    assert first.text == "hello\nstill me"
    assert (second.line, second.sender) == (3, "Tan")


def test_system_notice_has_no_sender():
    [message] = parse_chat("28/12/2026, 19:43 - Messages are end-to-end encrypted.")
    assert message.sender is None
    assert message.text == "Messages are end-to-end encrypted."


def test_text_before_the_first_timestamp_is_kept():
    messages = parse_chat("Exported chat\n[28/12/2026, 19:43:10] Mei: hello")
    assert messages[0].raw == "Exported chat"
    assert messages[1].line == 2


def test_no_character_is_lost_between_file_and_messages():
    text = "x\u200b\n\U000e0041[28/12/2026, 19:43:10] Mei: a\u2028b\n\n28/12/2026, 7:43 pm - T: c\n"
    assert "\n".join(m.raw for m in parse_chat(text)) == text


def test_loaded_chat_keeps_the_hash_of_the_original_file(tmp_path):
    path = tmp_path / "chat.txt"
    path.write_bytes(b"\xef\xbb\xbf[28/12/2026, 19:43:10] Mei: hello\r\nbye")
    evidence = load(path)
    assert evidence.kind == "chat"
    assert evidence.text == "[28/12/2026, 19:43:10] Mei: hello\nbye"
    assert evidence.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


def test_unreadable_files_are_refused_with_a_reason(tmp_path):
    binary = tmp_path / "chat.txt"
    binary.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(ValueError, match="chat.txt is not UTF-8 text"):
        load(binary)
    with pytest.raises(ValueError, match="photo.jpg is not a supported file type"):
        load(tmp_path / "photo.jpg")
