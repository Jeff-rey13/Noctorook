"""Load and sample the CrackedPDFs benchmark.

Files come in sets of three: an original, a copy with harmless added text, and a
copy with an injected instruction. The last two are altered by the same methods.
"""

import json
import tarfile
from pathlib import Path
from typing import Literal

import pandas as pd
from huggingface_hub import snapshot_download

from noctorook.data import DATA_DIR

REPOSITORY = "volkthienpreecha/crackedpdfs"
REVISION = "245bc98ec7e838346ee6fd5bdf5fed1b16d2a3e5"
FOLDER = DATA_DIR / "crackedpdfs"
ARCHIVES = {"benign": "pdfs/benign.tar.gz", "injected": "pdfs/injected.tar.gz"}
NEEDED = ["data/metadata.parquet", "data/splits.json", *ARCHIVES.values()]

REGIMES = ("spatial_regime", "rendering_regime", "structural_regime")
SEED = 2026


def download() -> None:
    snapshot_download(
        REPOSITORY,
        repo_type="dataset",
        revision=REVISION,
        local_dir=FOLDER,
        allow_patterns=NEEDED,
    )
    for name, archive in ARCHIVES.items():
        extract(FOLDER / archive, name, FOLDER)


def extract(archive: Path, name: str, folder: Path) -> None:
    """Unpack the archive's top folder `name`, unless that was already done."""
    finished = folder / f"{name}.unpacked"  # without it, a stopped run would look complete
    if finished.exists():
        return
    with tarfile.open(archive) as tar:
        tar.extractall(folder, filter="data")
    finished.touch()


def load_split(split: Literal["train", "val", "test"], folder: Path = FOLDER) -> pd.DataFrame:
    """Return the official split. Do not tune anything on the test split."""
    metadata = pd.read_parquet(folder / "data" / "metadata.parquet")
    ids = json.loads((folder / "data" / "splits.json").read_text())[f"{split}_ids"]
    files = metadata[metadata["pdf_id"].isin(ids)].copy()
    if len(files) != len(ids):
        raise ValueError(f"the {split} split lists {len(ids)} files, metadata has {len(files)}")
    confounder = files["pdf_role"] == "benign_confounder"
    for regime in REGIMES:  # the plain columns say "none" for confounders, though they are altered
        files.loc[confounder, regime] = files.loc[confounder, f"confounder_physical_{regime}"]
    return files.reset_index(drop=True)


def sample_sets(files: pd.DataFrame, count: int) -> pd.DataFrame:
    """Pick whole sets of three, so each altered file is compared with its own original."""
    sets = files["triad_id"].drop_duplicates()
    chosen = sets.sample(min(count, len(sets)), random_state=SEED)
    return files[files["triad_id"].isin(chosen)]


if __name__ == "__main__":
    download()
