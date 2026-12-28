"""Find content that software reads but a person cannot see."""

from pathlib import Path

from noctorook.detect.characters import scan_chat
from noctorook.models import Finding
from noctorook.readers import load


def scan(path: Path) -> list[Finding]:
    return scan_chat(load(path).text)
