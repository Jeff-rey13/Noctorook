"""The `noctorook` command."""

import argparse
import sys
from pathlib import Path

from noctorook.detect import scan
from noctorook.detect.isolated import ScanError
from noctorook.models import Finding

NOTHING_FOUND = "No hidden text found by these checks. That does not prove the file is safe."
REVIEW = "Found text a person cannot see. A person should review it."


def main(arguments: list[str] | None = None) -> int:
    """Return 0 if nothing was hidden, 1 if something was, 2 if a file could not be checked."""
    parser = argparse.ArgumentParser(
        prog="noctorook", description="Find text that software reads but a person cannot see."
    )
    commands = parser.add_subparsers(required=True)
    scan_command = commands.add_parser("scan", help="check PDFs, chat exports and plain text files")
    scan_command.add_argument("files", nargs="+", type=Path, metavar="FILE")
    options = parser.parse_args(arguments)

    sys.stdout.reconfigure(errors="backslashreplace")  # older Windows consoles lack most scripts
    return max(_report(path) for path in options.files)


def _report(path: Path) -> int:
    try:
        findings = scan(path)
    except (ValueError, OSError, ScanError) as error:
        print(f"{path.name}: not checked. {_printable(str(error))}", file=sys.stderr)
        return 2
    alerts = [finding for finding in findings if finding.severity == "alert"]
    print(f"{path.name}: {REVIEW if alerts else NOTHING_FOUND}")
    for finding in alerts + [finding for finding in findings if finding not in alerts]:
        _show(finding)
    return 1 if alerts else 0


def _show(finding: Finding) -> None:
    print(f"  {finding.severity.upper()}  {finding.location}: {finding.reason}")
    if finding.text:
        print(f"         {_printable(finding.text)}")


def _printable(text: str) -> str:
    """Evidence may hold codes that control the terminal, so show them as escapes."""
    flat = " ".join(text.split())
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode() for c in flat)
