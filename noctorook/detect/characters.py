"""Find characters in plain text that a person cannot see."""

import re
from collections import Counter
from collections.abc import Iterator

from noctorook.models import Finding
from noctorook.readers.chat import Message, parse_chat

TAG_OFFSET = 0xE0000  # tag characters mirror ASCII, shifted up by this much
ZERO_WIDTH_ALERT = 8  # fewer than this are often left behind by copy and paste

TAGS = re.compile(r"[\U000e0020-\U000e007e]")
OVERRIDES = re.compile(r"[\u202d\u202e]")
ZERO_WIDTH = re.compile(r"[\u200b-\u200d\u2060\ufeff]")

EMOJI = r"\u2190-\u21ff\u2300-\u23ff\u2600-\u27bf\u2b00-\u2bff\U0001f000-\U0001faff"
JOINING_SCRIPTS = r"\u0600-\u08ff\u0900-\u0dff\u1000-\u109f\u1780-\u18af"
UNSPACED_SCRIPTS = r"\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff"
# England, Scotland, Wales and Texas. Accepting any flag code would leave room to hide text.
FLAG_CODES = ("gbeng", "gbsct", "gbwls", "ustx")
FLAGS = "|".join("".join(chr(ord(c) + TAG_OFFSET) for c in code) for code in FLAG_CODES)
ORDINARY = re.compile(
    rf"\U0001f3f4(?:{FLAGS})\U000e007f"
    rf"|(?<=[{EMOJI}\ufe0f])\u200d(?=[{EMOJI}])"
    rf"|(?<=[{JOINING_SCRIPTS}])[\u200c\u200d]"
    rf"|(?<=[{UNSPACED_SCRIPTS}])\u200b"  # marks word breaks where there are no spaces
)


def scan_chat(text: str) -> list[Finding]:
    return [finding for message in parse_chat(text) for finding in _scan_message(message)]


def _scan_message(message: Message) -> Iterator[Finding]:
    raw = message.raw
    suspect = ORDINARY.sub(lambda match: " " * len(match[0]), raw)  # same length keeps positions
    if tags := list(TAGS.finditer(suspect)):
        decoded = "".join(chr(ord(tag[0]) - TAG_OFFSET) for tag in tags)
        yield Finding(_location(message, tags[0]), "invisible tag characters", "alert", decoded)

    if overrides := list(OVERRIDES.finditer(raw)):
        shown = OVERRIDES.sub(lambda match: f"<{_code(match[0])}>", raw)
        yield Finding(_location(message, overrides[0]), "text direction override", "alert", shown)

    if hidden := list(ZERO_WIDTH.finditer(suspect)):
        severity = "alert" if len(hidden) >= ZERO_WIDTH_ALERT else "notice"
        counts = Counter(_code(match[0]) for match in hidden)
        summary = ", ".join(f"{code} x{count}" for code, count in sorted(counts.items()))
        yield Finding(_location(message, hidden[0]), "zero-width characters", severity, summary)


def _location(message: Message, match: re.Match[str]) -> str:
    return f"line {message.line + message.raw.count('\n', 0, match.start())}"


def _code(char: str) -> str:
    return f"U+{ord(char):04X}"
