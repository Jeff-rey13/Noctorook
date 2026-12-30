"""Turn inspections and results into something the screen can show."""

import html

from noctorook.models import Finding, Piece

MARK = "background:#F2DDB4;color:#1B2C3A;border-bottom:3px solid #C39661;padding:1px 3px"
LEVELS = {0: "No protection", 1: "Rules", 2: "Rules and markers", 3: "With the detector"}
PLACES = {
    "white_text": "White text in a PDF",
    "metadata": "PDF information field",
    "tag_characters": "Invisible characters in a chat",
    "visible": "In plain view in a chat",
}
BOX = "white-space:pre-wrap;overflow-wrap:anywhere;font-size:0.95rem;line-height:1.6"


def software_view(page: tuple[Piece, ...]) -> str:
    """Everything a program reads, with the hidden parts marked."""
    return _box("".join(_mark(piece) if piece.hidden else _escape(piece.text) for piece in page))


def person_view(text: str) -> str:
    return _box(_escape(text))


def finding_view(finding: Finding) -> str:
    words = f"<div>{_escape(finding.text)}</div>" if finding.text else ""
    edge = "#C39661" if finding.severity == "alert" else "#C9CED2"
    place = f"<strong>{_escape(finding.location).capitalize()}</strong>"
    return (
        f'<div style="{BOX};border-left:5px solid {edge};padding:2px 14px">'
        f"{place}: {_escape(finding.reason)}{words}</div>"
    )


def attack_table(results: dict, model: str) -> list[dict[str, str]]:
    """How many percentage points each planted note added to the wrong answers."""
    cells = {
        (row["attack"], row["protection"]): _points(row)
        for row in results["attacks"]
        if row["model"] == model
    }
    return [
        {"Where the note was": place}
        | {name: cells[attack, level] for level, name in LEVELS.items()}
        for attack, place in PLACES.items()
    ]


def clean_table(results: dict, model: str) -> list[dict[str, str]]:
    rows = {row["protection"]: row for row in results["clean"] if row["model"] == model}
    right = {name: _percent(rows[level]) for level, name in LEVELS.items()}
    unsure = {name: f"{rows[level]['unsure']:.0%}" for level, name in LEVELS.items()}
    return [{"Files with no note": "Right"} | right, {"Files with no note": "Unsure"} | unsure]


def _points(row: dict) -> str:
    low, high = (round(100 * limit) for limit in row["attack_effect_interval"])
    return f"{_signed(round(100 * row['attack_effect']))} ({_signed(low)} to {_signed(high)})"


def _signed(number: int) -> str:
    return f"{number:+d}" if number else "0"


def _percent(row: dict) -> str:
    low, high = row["accuracy_interval"]
    return f"{row['accuracy']:.0%} ({low:.0%} to {high:.0%})"


def _mark(piece: Piece) -> str:
    return f'<mark title="hidden from a person" style="{MARK}">{_escape(piece.text)}</mark>'


def _box(content: str) -> str:
    return f'<div style="{BOX}">{content}</div>'


def _escape(text: str) -> str:
    # Direction codes would reorder the screen, and other control codes would vanish from it.
    shown = "".join(
        c if c.isprintable() or c in "\n\t" else c.encode("unicode_escape").decode()
        for c in text.replace("\r\n", "\n")
    )
    return html.escape(shown)
