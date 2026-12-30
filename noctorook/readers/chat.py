"""Read WhatsApp-style exports and other plain text."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from noctorook.models import Evidence

DATE = r"\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}"
TIME = r"\d{1,2}:\d{2}(?::\d{2})?(?:\s?[AaPp]\.?\s?[Mm]\.?)?"
MESSAGE_START = re.compile(
    r"[\u200e\u200f]*"  # iPhone exports put a direction mark before attachments
    rf"(?:\[(?P<bracketed>{DATE},?\s{TIME})\]\s?|(?P<dashed>{DATE},?\s{TIME})\s[-\u2013]\s)"
    r"(?P<body>.*)"
)


@dataclass(frozen=True)
class Message:
    line: int
    timestamp: str | None
    sender: str | None
    text: str
    raw: str  # the lines exactly as exported, so nothing hidden is lost


def load_chat(path: Path) -> Evidence:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path.name} is not UTF-8 text, save it again as UTF-8") from error
    return Evidence(
        path=str(path),
        sha256=hashlib.sha256(data).hexdigest(),
        kind="chat",
        text=text.replace("\r\n", "\n"),
        metadata={},
        pages=(),
    )


def parse_chat(text: str) -> list[Message]:
    """Split an export into messages. Lines with no timestamp join the message above."""
    blocks: list[tuple[int, list[str]]] = []
    # splitlines() also breaks on characters such as U+2028, which would shift line numbers
    for number, line in enumerate(text.split("\n"), 1):
        if MESSAGE_START.match(line) or not blocks:
            blocks.append((number, [line]))
        else:
            blocks[-1][1].append(line)
    return [_message(number, lines) for number, lines in blocks]


def _message(number: int, lines: list[str]) -> Message:
    raw = "\n".join(lines)
    start = MESSAGE_START.match(lines[0])
    if start is None:
        return Message(number, None, None, raw, raw)
    sender, colon, first = start["body"].partition(": ")
    if not colon:  # system notices have no sender
        sender, first = None, start["body"]
    text = "\n".join([first, *lines[1:]])
    return Message(number, start["bracketed"] or start["dashed"], sender, text, raw)
