"""Find content that software reads but a person cannot see."""

from pathlib import Path

from noctorook.detect.characters import scan_chat
from noctorook.detect.visibility import scan_pages
from noctorook.models import Finding
from noctorook.readers import load
from noctorook.readers.pdf import open_pdf


def scan(path: Path) -> list[Finding]:
    evidence = load(path)
    if evidence.kind == "chat":
        return scan_chat(evidence.text)
    return scan_pages(open_pdf(path.read_bytes(), path.name)) + [
        Finding("document information", f"metadata field {field}", "notice", value)
        for field, value in evidence.metadata.items()
    ]
