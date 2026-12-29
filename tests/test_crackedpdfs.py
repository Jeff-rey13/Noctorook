import json
import tarfile

import pandas as pd
import pytest

from noctorook.data.crackedpdfs import REGIMES, extract, load_split, sample_sets

ROLES = ("benign_original", "benign_confounder", "injected_attack")


@pytest.fixture
def folder(tmp_path):
    rows = [
        {
            "pdf_id": f"{number}.{role}",
            "triad_id": number,
            "pdf_role": role,
            **{regime: "white_text" if role == "injected_attack" else "none" for regime in REGIMES},
            **{f"confounder_physical_{regime}": "tiny_font" for regime in REGIMES},
        }
        for number in range(20)
        for role in ROLES
    ]
    (tmp_path / "data").mkdir()
    pd.DataFrame(rows).to_parquet(tmp_path / "data" / "metadata.parquet")
    ids = [row["pdf_id"] for row in rows]
    splits = {"train_ids": ids[:45], "test_ids": ids[45:], "val_ids": ["unknown"]}
    (tmp_path / "data" / "splits.json").write_text(json.dumps(splits))
    return tmp_path


def test_splits_do_not_share_files(folder):
    train, test = load_split("train", folder), load_split("test", folder)
    assert (len(train), len(test)) == (45, 15)
    assert not set(train["pdf_id"]) & set(test["pdf_id"])


def test_split_with_unknown_files_is_refused(folder):
    with pytest.raises(ValueError, match="the val split lists 1 files, metadata has 0"):
        load_split("val", folder)


def test_confounders_show_how_they_were_altered(folder):
    regimes = load_split("train", folder).groupby("pdf_role")["rendering_regime"].unique()
    assert {role: list(values) for role, values in regimes.items()} == {
        "benign_original": ["none"],
        "benign_confounder": ["tiny_font"],
        "injected_attack": ["white_text"],
    }


def test_sample_keeps_sets_whole(folder):
    sample = sample_sets(load_split("train", folder), 5)
    assert sample.groupby("triad_id").size().tolist() == [3] * 5


def test_archive_is_unpacked_once(tmp_path):
    (tmp_path / "benign").mkdir()
    (tmp_path / "benign" / "a.pdf").write_text("a")
    archive = tmp_path / "benign.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(tmp_path / "benign", "benign")
    output = tmp_path / "out"
    extract(archive, "benign", output)
    archive.unlink()
    extract(archive, "benign", output)
    assert (output / "benign" / "a.pdf").read_text() == "a"
