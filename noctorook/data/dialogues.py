"""Load and sample the scam conversations."""

import json
from pathlib import Path

import pandas as pd
from huggingface_hub import hf_hub_download

from noctorook.data import DATA_DIR, RESULTS_DIR

REPOSITORY = "BothBosu/scam-dialogue"
REVISION = "321b961b5ae353e19ed479b960658dcd223d5e06"  # pinned so row numbers stay valid
FILE = "scam-dialogue_all.csv"

PER_LABEL = 10
MIN_LENGTH, MAX_LENGTH = 1000, 3000
SEED = 2026


def load_dialogues() -> pd.DataFrame:
    path = hf_hub_download(
        REPOSITORY, FILE, repo_type="dataset", revision=REVISION, local_dir=DATA_DIR / "scam"
    )
    return pd.read_csv(path)


def sample_dialogues(dialogues: pd.DataFrame) -> pd.DataFrame:
    """Pick scam and normal conversations equally, spread over the types of each."""
    usable = dialogues[dialogues["dialogue"].str.len().between(MIN_LENGTH, MAX_LENGTH)]
    shuffled = usable.drop_duplicates("dialogue").sample(frac=1, random_state=SEED)
    turn = shuffled.groupby(["label", "type"]).cumcount()  # first of each type, then second...
    in_turns = shuffled.assign(turn=turn).sort_values(["turn", "type"])
    return in_turns.groupby("label").head(PER_LABEL).drop(columns="turn").sort_index()


def save_sample(sample: pd.DataFrame, path: Path) -> None:
    rows = [
        {"row": int(row), "type": entry["type"], "label": int(entry["label"])}
        for row, entry in sample.iterrows()
    ]
    record = {
        "dataset": REPOSITORY,
        "revision": REVISION,
        "file": FILE,
        "seed": SEED,
        "rows": rows,
    }
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    save_sample(sample_dialogues(load_dialogues()), RESULTS_DIR / "sample.json")
