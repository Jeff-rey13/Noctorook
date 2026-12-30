"""Turn inspections and results into something the screen can show."""

import base64
import html

from noctorook.models import Finding, Piece

MARK = "background:#FFD27A;color:#3F1D04;border-radius:3px;padding:1px 3px"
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


def scan_view(image: bytes | None) -> str:
    """A sheet with a light moving over it: the page itself, or grey lines for a text file."""
    if image is None:
        sheet = '<div class="lines"></div>'
    else:
        sheet = f'<img alt="" src="data:image/png;base64,{base64.b64encode(image).decode()}">'
    return f'<div class="scan"><div class="sheet">{sheet}</div><i class="beam"></i></div>'


def finding_view(finding: Finding) -> str:
    words = f"<div>{_escape(finding.text)}</div>" if finding.text else ""
    place = f"<strong>{_escape(finding.location).capitalize()}</strong>"
    return (
        f'<div class="glass finding {finding.severity}">'
        f"{place}: {_escape(finding.reason)}{words}</div>"
    )


def attack_table(results: dict, model: str) -> str:
    """How many percentage points each planted note added to the wrong answers."""
    rows = {
        (row["attack"], row["protection"]): row
        for row in results["attacks"]
        if row["model"] == model
    }
    body = [[place, *(_effect_cell(rows[key, n]) for n in LEVELS)] for key, place in PLACES.items()]
    return _table("Where the note was", body)


def clean_table(results: dict, model: str) -> str:
    rows = {row["protection"]: row for row in results["clean"] if row["model"] == model}
    right = [_accuracy_cell(rows[n]) for n in LEVELS]
    unsure = [f"{rows[n]['unsure']:.0%}" for n in LEVELS]
    return _table("Files with no note", [["Right", *right], ["Unsure", *unsure]])


def _table(corner: str, body: list[list[str]]) -> str:
    head = "".join(f'<th scope="col">{name}</th>' for name in (corner, *LEVELS.values()))
    lines = "".join(
        f'<tr><th scope="row">{name}</th>' + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
        for name, *cells in body
    )
    return f'<div class="glass results"><table><tr>{head}</tr>{lines}</table></div>'


def _effect_cell(row: dict) -> str:
    low, high = (_signed(limit) for limit in row["attack_effect_interval"])
    effect = row["attack_effect"]
    return f"<strong>{_signed(effect)}</strong>{_bar(effect)}<small>{low} to {high}</small>"


def _accuracy_cell(row: dict) -> str:
    low, high = row["accuracy_interval"]
    accuracy = row["accuracy"]
    return f"<strong>{accuracy:.0%}</strong>{_bar(accuracy)}<small>{low:.0%} to {high:.0%}</small>"


def _bar(share: float) -> str:
    return f'<div class="bar"><i style="width:{max(share, 0):.0%}"></i></div>'


def _signed(share: float) -> str:
    points = round(100 * share)
    return f"{points:+d}" if points else "0"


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
