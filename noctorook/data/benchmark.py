"""Measure the PDF detector on CrackedPDFs.

    python -m noctorook.data.benchmark train --sets 200
    python -m noctorook.data.benchmark test

An alert on an untouched original is a false alarm. Both altered copies hold added
text, so an alert there is correct wherever that text is out of sight.
"""

import argparse
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from noctorook.data import RESULTS_DIR
from noctorook.data.crackedpdfs import FOLDER, REPOSITORY, REVISION, load_split, sample_sets
from noctorook.detect import scan
from noctorook.detect.isolated import ScanError

RUNS_DIR = Path("runs")
WORKERS = 8  # each scan is its own process

logger = logging.getLogger(__name__)


def scan_files(files: pd.DataFrame, folder: Path = FOLDER) -> pd.DataFrame:
    """Add the number of alerts, any error and the seconds taken for each file."""
    with ThreadPoolExecutor(WORKERS) as pool:
        outcomes = list(pool.map(_scan_one, [folder / path for path in files["file_path"]]))
    return files.reset_index(drop=True).join(pd.DataFrame(outcomes))


def _scan_one(path: Path) -> dict:
    start = time.perf_counter()
    alerts, error = 0, None
    try:
        alerts = sum(finding.severity == "alert" for finding in scan(path))
    except (ValueError, OSError, ScanError) as problem:
        error = str(problem)
    return {"alerts": alerts, "error": error, "seconds": time.perf_counter() - start}


def summarise(scanned: pd.DataFrame) -> dict:
    """Count files with an alert. Files that failed are listed apart and never count as found."""
    failed = scanned[scanned["error"].notna()]
    checked = scanned[scanned["error"].isna()]
    altered = checked[checked["pdf_role"] != "benign_original"]
    return {
        "files": len(scanned),
        "by_role": _rates(checked, ["pdf_role"]),
        "by_regime": _rates(altered, ["pdf_role", "rendering_regime", "spatial_regime"]),
        "failed": failed[["pdf_id", "error"]].to_dict("records"),
        "median_seconds_per_file": round(float(scanned["seconds"].median()), 2),
        "files_scanned_at_once": WORKERS,
    }


def _rates(files: pd.DataFrame, columns: list[str]) -> list[dict]:
    rows = []
    for values, group in files.groupby(columns):
        flagged = int((group["alerts"] > 0).sum())
        rows.append(
            dict(zip(columns, values, strict=True))
            | {
                "files": len(group),
                "with_alert": flagged,
                "percent": round(100 * flagged / len(group), 1),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the PDF detector on CrackedPDFs")
    parser.add_argument("split", choices=["train", "test"])
    parser.add_argument("--sets", type=int, help="sample this many sets of three files")
    options = parser.parse_args()

    output = (RESULTS_DIR if options.split == "test" else RUNS_DIR) / "detector.json"
    if options.split == "test" and (options.sets or output.exists()):
        parser.error("the test split is run once and in full, and results/detector.json is kept")

    files = load_split(options.split)
    if options.sets:
        files = sample_sets(files, options.sets)
    logger.info("scanning %d files", len(files))
    scanned = scan_files(files)

    RUNS_DIR.mkdir(exist_ok=True)
    scanned.to_parquet(RUNS_DIR / f"detector-{options.split}.parquet")  # to look into misses
    source = {"dataset": REPOSITORY, "revision": REVISION, "split": options.split}
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(source | summarise(scanned), indent=2) + "\n", encoding="utf-8")
    logger.info("wrote %s", output)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
