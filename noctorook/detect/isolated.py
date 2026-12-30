"""Scan a PDF in a separate process, because a hostile file can crash or hang the parser."""

import json
import subprocess
import sys
from pathlib import Path

from noctorook.detect.unchecked import list_unchecked
from noctorook.detect.visibility import check_pages
from noctorook.models import Finding, Inspection
from noctorook.readers import load
from noctorook.readers.pdf import open_pdf

TIMEOUT_SECONDS = 60


class ScanError(Exception):
    """The scan did not finish, so nothing is known about the file."""


def inspect_pdf(path: Path) -> Inspection:
    # -P keeps the current folder off the import path, where evidence could plant a module
    command = [sys.executable, "-P", "-m", __name__, str(path.resolve())]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise ScanError(f"{path.name} took longer than {TIMEOUT_SECONDS} seconds") from error
    if result.returncode != 0:
        raise ScanError(f"{path.name} crashed the PDF reader (exit code {result.returncode})")
    reply = json.loads(result.stdout)
    if "refused" in reply:
        raise ValueError(reply["refused"])
    return Inspection.from_dict(reply)


def _inspect_here(path: Path) -> Inspection:
    evidence = load(path)
    document = open_pdf(path.read_bytes(), path.name)
    alerts, visible_pages = check_pages(document)
    notices = [
        Finding("document information", f"metadata field {field}", "notice", value)
        for field, value in evidence.metadata.items()
    ]
    return Inspection(
        evidence, (*alerts, *list_unchecked(document), *notices), "\n".join(visible_pages)
    )


def _main() -> None:
    try:
        reply = _inspect_here(Path(sys.argv[1])).to_dict()
    except (ValueError, OSError) as error:
        reply = {"refused": str(error)}
    print(json.dumps(reply))


if __name__ == "__main__":
    _main()
