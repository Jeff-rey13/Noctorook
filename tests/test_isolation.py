import subprocess
import sys

import pytest
from pdf_samples import make_pdf

from noctorook import readers
from noctorook.detect import isolated, scan


def write(path, data):
    path.write_bytes(data)
    return path


def test_pdf_with_too_many_pages_is_refused(tmp_path):
    path = write(tmp_path / "long.pdf", make_pdf(*[lambda c: None] * 51))
    with pytest.raises(ValueError, match="long.pdf has 51 pages, the limit is 50"):
        scan(path)


def test_pdf_with_a_giant_page_is_refused(tmp_path):
    path = write(tmp_path / "giant.pdf", make_pdf(lambda c: c.setPageSize((14_000, 14_000))))
    with pytest.raises(ValueError, match="giant.pdf page 1 is too large to draw"):
        scan(path)


@pytest.mark.parametrize("name", ["big.pdf", "big.txt"])
def test_file_over_the_size_limit_is_refused(tmp_path, monkeypatch, name):
    monkeypatch.setattr(readers, "MAX_MEGABYTES", 0.001)
    with pytest.raises(ValueError, match=f"{name} is 0.0 MB, the limit is 0.001 MB"):
        readers.load(write(tmp_path / name, b"x" * 2000))


def test_damaged_pdf_is_refused_with_a_reason(tmp_path):
    with pytest.raises(ValueError, match="could not be opened as a PDF"):
        scan(write(tmp_path / "broken.pdf", b"%PDF-1.7 nonsense"))


def test_slow_scan_is_stopped(tmp_path, monkeypatch):
    monkeypatch.setattr(isolated, "TIMEOUT_SECONDS", 0.01)
    with pytest.raises(isolated.ScanError, match="took longer than"):
        scan(write(tmp_path / "slow.pdf", make_pdf(lambda c: None)))


def test_crash_in_the_pdf_reader_is_reported(tmp_path, monkeypatch):
    crash = [sys.executable, "-c", "import os; os._exit(5)"]
    run = subprocess.run
    monkeypatch.setattr(isolated.subprocess, "run", lambda _, **options: run(crash, **options))
    with pytest.raises(isolated.ScanError, match="crashed the PDF reader .exit code 5"):
        scan(write(tmp_path / "bad.pdf", make_pdf(lambda c: None)))


def test_code_planted_beside_the_evidence_is_not_run(tmp_path, monkeypatch):
    (tmp_path / "json.py").write_text("raise SystemExit(3)")
    monkeypatch.chdir(tmp_path)
    scan(write(tmp_path / "report.pdf", make_pdf(lambda c: None)))
