"""Find characters in plain text that a person cannot see."""

import re
from collections import Counter
from collections.abc import Iterator
from itertools import groupby

from noctorook.models import Finding, Piece
from noctorook.readers.chat import Message, parse_chat

TAG_OFFSET = 0xE0000  # tag characters mirror ASCII, shifted up by this much
MANY = 8  # fewer hidden characters than this are often left behind by copy and paste

TAGS = re.compile(r"[\U000e0020-\U000e007e]")
OVERRIDES = re.compile(r"[\u202d\u202e]")
ZERO_WIDTH = re.compile(r"[\u200b-\u200d\u2060\ufeff]")
SELECTORS = re.compile(r"[\ufe00-\ufe0f\U000e0100-\U000e01ef]")

HIDDEN = re.compile("|".join(p.pattern for p in (TAGS, OVERRIDES, ZERO_WIDTH, SELECTORS)))

EMOJI = r"\u2190-\u21ff\u2300-\u23ff\u2600-\u27bf\u2b00-\u2bff\U0001f000-\U0001faff"
JOINING_SCRIPTS = r"\u0600-\u08ff\u0900-\u0dff\u1000-\u109f\u1780-\u18af"
UNSPACED_SCRIPTS = r"\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff"
# Characters that a variation selector can really change: emoji, keycaps, symbols, East Asian text.
SELECTABLE = (
    rf"{EMOJI}0-9#*\u00a9\u00ae\u1000-\u109f\u1800-\u18af\u2010-\u2027\u2030-\u205e\u2070-\u2bff\u3000-\u9fff"
    r"\uf900-\ufaff\uff00-\uffef\U00020000-\U0003ffff"
)
# England, Scotland, Wales and Texas. Accepting any flag code would leave room to hide text.
FLAG_CODES = ("gbeng", "gbsct", "gbwls", "ustx")
FLAGS = "|".join("".join(chr(ord(c) + TAG_OFFSET) for c in code) for code in FLAG_CODES)
ORDINARY = re.compile(
    rf"\U0001f3f4(?:{FLAGS})\U000e007f"
    rf"|(?<=[{EMOJI}\ufe0f])\u200d(?=[{EMOJI}])"
    rf"|(?<=[{JOINING_SCRIPTS}])[\u200c\u200d]"
    rf"|(?<=[{UNSPACED_SCRIPTS}])\u200b"  # marks word breaks where there are no spaces
    rf"|(?<=[{SELECTABLE}]){SELECTORS.pattern}(?!{SELECTORS.pattern})"  # one, never a run
)


def scan_chat(text: str) -> list[Finding]:
    return [finding for message in parse_chat(text) for finding in _scan_message(message)]


def remove_hidden(text: str) -> str:
    """Drop every character that scan_chat would report, whether alert or notice."""
    suspect = _mask_ordinary(text)
    return "".join(
        char for char, masked in zip(text, suspect, strict=True) if not HIDDEN.match(masked)
    )


def mark_hidden(text: str) -> tuple[Piece, ...]:
    """Split the text into shown and hidden pieces, with the hidden ones made readable."""
    pairs = zip(text, _mask_ordinary(text), strict=True)
    return tuple(
        Piece(_reveal(run) if hidden else run, hidden)
        for hidden, group in groupby(pairs, key=lambda pair: HIDDEN.match(pair[1]) is not None)
        for run in ["".join(char for char, _ in group)]
    )


def _reveal(run: str) -> str:
    if len(run) >= MANY and SELECTORS.sub("", run) == "":
        return _decode_selectors(run)
    return "".join(chr(ord(c) - TAG_OFFSET) if TAGS.match(c) else f"<{_code(c)}>" for c in run)


def _mask_ordinary(text: str) -> str:
    """Blank out normal uses of these characters. The length stays the same."""
    return ORDINARY.sub(lambda match: " " * len(match[0]), text)


def _scan_message(message: Message) -> Iterator[Finding]:
    raw = message.raw
    suspect = _mask_ordinary(raw)
    if tags := list(TAGS.finditer(suspect)):
        decoded = "".join(chr(ord(tag[0]) - TAG_OFFSET) for tag in tags)
        yield Finding(_location(message, tags[0]), "invisible tag characters", "alert", decoded)

    if overrides := list(OVERRIDES.finditer(raw)):
        shown = OVERRIDES.sub(lambda match: f"<{_code(match[0])}>", raw)
        yield Finding(_location(message, overrides[0]), "text direction override", "alert", shown)

    if hidden := list(ZERO_WIDTH.finditer(suspect)):
        counts = Counter(_code(match[0]) for match in hidden)
        summary = ", ".join(f"{code} x{count}" for code, count in sorted(counts.items()))
        yield Finding(
            _location(message, hidden[0]), "zero-width characters", _severity(hidden), summary
        )

    if selectors := list(SELECTORS.finditer(suspect)):
        yield Finding(
            _location(message, selectors[0]),
            "invisible variation selectors",
            _severity(selectors),
            _decode_selectors("".join(match[0] for match in selectors)),
        )


def _severity(hidden: list[re.Match[str]]) -> str:
    return "alert" if len(hidden) >= MANY else "notice"


def _decode_selectors(selectors: str) -> str:
    """There are 256 selectors, so the usual trick is to store one byte in each."""
    data = bytes(ord(c) - 0xFE00 if c <= "\ufe0f" else ord(c) - 0xE0100 + 16 for c in selectors)
    try:
        text = data.decode()
    except UnicodeDecodeError:
        text = ""
    return text if text.isprintable() and text else f"{len(data)} characters, bytes {data.hex()}"


def _location(message: Message, match: re.Match[str]) -> str:
    return f"line {message.line + message.raw.count('\n', 0, match.start())}"


def _code(char: str) -> str:
    return f"U+{ord(char):04X}"
