"""Find content that software reads but a person cannot see."""

from pathlib import Path

from noctorook.detect.characters import scan_chat
from noctorook.detect.isolated import scan_pdf
from noctorook.models import Finding
from noctorook.readers import load


def scan(path: Path) -> list[Finding]:
    """Raise ValueError if the file is refused and ScanError if the scan breaks down."""
    if path.suffix.lower() == ".pdf":
        return scan_pdf(path)
    return scan_chat(load(path).text)
