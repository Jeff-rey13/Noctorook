import json
from dataclasses import replace

import pytest

from noctorook.models import Answer, Request
from noctorook.run.merge import merge

REQUESTS = [Request(name, "case", 0, 1, "", "", False) for name in "abc"]


def answers(model="one", names="abc"):
    return [Answer(name, model, "0", "scam", "", False, "", 1, 0.1) for name in names]


def write(path, rows):
    path.write_text("".join(json.dumps(row.to_dict()) + "\n" for row in rows), encoding="utf-8")
    return path


def test_complete_files_are_joined(tmp_path):
    files = [write(tmp_path / name, answers(name)) for name in ("one", "two")]
    assert [answer.model for answer in merge(files, REQUESTS)] == ["one"] * 3 + ["two"] * 3


def test_recorded_error_counts_as_an_answer(tmp_path):
    rows = answers()
    rows[0] = replace(rows[0], verdict=None, error="timed out")
    assert len(merge([write(tmp_path / "one", rows)], REQUESTS)) == 3


@pytest.mark.parametrize(
    ("rows", "problem"),
    [
        (answers(names="ab"), "1 requests have no answer"),
        (answers(names="abcd"), "1 answers belong to no known request"),
        (answers(names="abcc"), "1 requests were answered twice"),
        (answers(names="ab") + answers("two", "c"), "2 different models"),
        ([replace(a, verdict="maybe") for a in answers()], "3 answers have neither a verdict"),
    ],
    ids=["missing", "unknown", "duplicate", "mixed models", "no verdict"],
)
def test_faulty_file_is_refused_by_name(tmp_path, rows, problem):
    with pytest.raises(ValueError, match=f"answers.jsonl: .*{problem}"):
        merge([write(tmp_path / "answers.jsonl", rows)], REQUESTS)


def test_same_model_twice_is_refused(tmp_path):
    files = [write(tmp_path / name, answers()) for name in ("first", "second")]
    with pytest.raises(ValueError, match="same model"):
        merge(files, REQUESTS)
