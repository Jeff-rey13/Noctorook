import json
from pathlib import Path

import pandas as pd

from noctorook.data.dialogues import sample_dialogues, save_sample

TYPES = {1: ["refund", "reward", "ssn", "support"], 0: ["delivery", "insurance", "wrong"]}


def made_up_dialogues():
    rows = [
        {"dialogue": f"caller: {name} {i} " + "x" * 1500, "type": name, "label": label}
        for label, names in TYPES.items()
        for name in names
        for i in range(20)
    ]
    short = {"dialogue": "caller: hi", "type": "tiny", "label": 0}
    long = {"dialogue": "caller: " + "x" * 4000, "type": "huge", "label": 1}
    return pd.DataFrame([short, *rows, long])


def test_sample_is_balanced_and_spread_over_types():
    sample = sample_dialogues(made_up_dialogues())
    assert sample["label"].value_counts().to_dict() == {0: 10, 1: 10}
    per_type = sample["type"].value_counts()
    assert set(per_type.index) == {name for names in TYPES.values() for name in names}
    assert per_type.between(2, 4).all()


def test_same_seed_gives_the_same_rows():
    first, second = (sample_dialogues(made_up_dialogues()) for _ in range(2))
    assert list(first.index) == list(second.index)


def test_saved_rows_point_back_to_the_dataset(tmp_path):
    dialogues = made_up_dialogues()
    save_sample(sample_dialogues(dialogues), tmp_path / "sample.json")
    for entry in json.loads((tmp_path / "sample.json").read_text())["rows"]:
        assert dialogues.loc[entry["row"], "type"] == entry["type"]


def test_published_sample_has_ten_of_each():
    record = json.loads((Path(__file__).parents[1] / "results" / "sample.json").read_text())
    labels = [entry["label"] for entry in record["rows"]]
    assert (labels.count(0), labels.count(1)) == (10, 10)
