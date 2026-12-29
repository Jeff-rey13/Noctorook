"""Find content that software reads but a person cannot see."""

from pathlib import Path

from noctorook.detect.characters import remove_hidden, scan_chat
from noctorook.detect.isolated import inspect_pdf
from noctorook.models import Finding, Inspection
from noctorook.readers import load


def inspect(path: Path) -> Inspection:
    """Raise ValueError if the file is refused and ScanError if the scan breaks down."""
    if path.suffix.lower() == ".pdf":
        return inspect_pdf(path)
    evidence = load(path)
    return Inspection(evidence, tuple(scan_chat(evidence.text)), remove_hidden(evidence.text))


def scan(path: Path) -> list[Finding]:
    return list(inspect(path).findings)
