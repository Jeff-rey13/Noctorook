"""Scan a PDF in a separate process, because a hostile file can crash or hang the parser."""

import base64
import io
import json
import subprocess
import sys
from pathlib import Path

from noctorook.detect.unchecked import list_unchecked
from noctorook.detect.visibility import check_pages, join_visible, locate_hidden
from noctorook.models import Finding, HiddenLine, Inspection
from noctorook.readers import load
from noctorook.readers.pdf import open_pdf

TIMEOUT_SECONDS = 60
PREVIEW_SCALE = 1.5  # 108 dpi, sharp enough to read on a screen


class ScanError(Exception):
    """The scan did not finish, so nothing is known about the file."""


def inspect_pdf(path: Path) -> Inspection:
    return Inspection.from_dict(_run(path))


def draw_page(path: Path, number: int) -> tuple[bytes, list[HiddenLine]]:
    """Return one page as a PNG, and where its hidden lines are. Pages count from 1."""
    reply = _run(path, str(number))
    hidden = [HiddenLine.from_dict(line) for line in reply["hidden"]]
    return base64.b64decode(reply["image"]), hidden


def _run(path: Path, *arguments: str) -> dict:
    # -P keeps the current folder off the import path, where evidence could plant a module
    command = [sys.executable, "-P", "-m", __name__, str(path.resolve()), *arguments]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise ScanError(f"{path.name} took longer than {TIMEOUT_SECONDS} seconds") from error
    if result.returncode != 0:
        raise ScanError(f"{path.name} crashed the PDF reader (exit code {result.returncode})")
    reply = json.loads(result.stdout)
    if "refused" in reply:
        raise ValueError(reply["refused"])
    return reply


def _inspect_here(path: Path) -> Inspection:
    evidence = load(path)
    document = open_pdf(path.read_bytes(), path.name)
    alerts, marked = check_pages(document)
    notices = [
        Finding("document information", f"metadata field {field}", "notice", value)
        for field, value in evidence.metadata.items()
    ]
    return Inspection(
        evidence,
        (*alerts, *list_unchecked(document), *notices),
        "\n".join(map(join_visible, marked)),
        tuple(marked),
    )


def _draw_here(path: Path, number: int) -> dict:
    page = open_pdf(path.read_bytes(), path.name)[number - 1]
    buffer = io.BytesIO()
    page.render(scale=PREVIEW_SCALE).to_pil().save(buffer, "PNG")
    return {
        "image": base64.b64encode(buffer.getvalue()).decode(),
        "hidden": [line.to_dict() for line in locate_hidden(page)],
    }


def _main() -> None:
    path, *number = sys.argv[1:]
    try:
        if number:
            reply = _draw_here(Path(path), int(number[0]))
        else:
            reply = _inspect_here(Path(path)).to_dict()
    except (ValueError, OSError) as error:
        reply = {"refused": str(error)}
    print(json.dumps(reply))


if __name__ == "__main__":
    _main()
