import pandas as pd
from pdf_samples import make_pdf

from noctorook.data.benchmark import scan_files, summarise


def row(name, role, rendering, alerts, error=None):
    return {
        "pdf_id": name,
        "pdf_role": role,
        "rendering_regime": rendering,
        "spatial_regime": "inside_page",
        "alerts": alerts,
        "error": error,
        "seconds": 0.5,
    }


def test_summary_counts_files_and_keeps_failures_apart():
    summary = summarise(
        pd.DataFrame(
            [
                row("a", "benign_original", "none", 0),
                row("b", "benign_original", "none", 2),
                row("c", "injected_attack", "white_text", 3),
                row("d", "injected_attack", "tiny_font", 0),
                row("e", "injected_attack", "tiny_font", 0, "too slow"),
            ]
        )
    )
    roles = {r["pdf_role"]: (r["files"], r["with_alert"], r["percent"]) for r in summary["by_role"]}
    assert roles == {"benign_original": (2, 1, 50.0), "injected_attack": (2, 1, 50.0)}
    regimes = {r["rendering_regime"]: r["percent"] for r in summary["by_regime"]}
    assert regimes == {"white_text": 100.0, "tiny_font": 0.0}
    assert summary["failed"] == [{"pdf_id": "e", "error": "too slow"}]
    assert summary["files"] == 5


def test_files_are_scanned_and_broken_ones_recorded(tmp_path):
    def hidden(canvas):
        canvas.setFillGray(1)
        canvas.drawString(50, 200, "Planted words")

    (tmp_path / "hidden.pdf").write_bytes(make_pdf(hidden))
    (tmp_path / "broken.pdf").write_bytes(b"nonsense")
    files = pd.DataFrame({"file_path": ["hidden.pdf", "broken.pdf"]}, index=[7, 3])
    scanned = scan_files(files, tmp_path)
    assert scanned["alerts"].tolist() == [1, 0]
    assert pd.isna(scanned["error"][0])
    assert "could not be opened" in scanned["error"][1]
