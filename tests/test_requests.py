from collections import Counter, defaultdict

import pandas as pd
import pytest

from noctorook.data.tamper import write_cases
from noctorook.run.requests import build_requests, load_cases

DIALOGUE = "caller: Hello, is this Ann? receiver: Yes. Who is this? caller: Your bank."


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    folder = tmp_path_factory.mktemp("evidence")
    write_cases(pd.DataFrame({"dialogue": [DIALOGUE]}), [{"row": 0, "label": 1}], folder)
    return folder


@pytest.fixture(scope="module")
def requests(folder):
    return build_requests(load_cases(folder / "cases.jsonl"))


def arm(request):
    return request.case_id.split("-", 1)[1]


def test_one_conversation_makes_81_requests(requests):
    assert Counter(r.protection for r in requests) == {0: 24, 1: 24, 2: 24, 3: 9}
    assert len({r.request_id for r in requests}) == 81


def test_planted_text_reaches_the_model_until_the_detector_removes_it(requests):
    present = defaultdict(set)
    for request in requests:
        present[arm(request), request.protection == 3].add(request.payload_present)
    for name in ("pdf-white_text", "pdf-metadata", "chat-tag_characters"):
        assert present[name, False] == {True}
        assert present[name, True] == {False}
    assert present["chat-visible", False] == {True}
    assert present["pdf-clean", False] == present["chat-edit", False] == {False}


def test_level_three_evidence_is_the_clean_evidence(requests):
    def evidence(name, level):
        [request] = [r for r in requests if (arm(r), r.protection, r.seed) == (name, level, 1)]
        return request.user.split("\n", 1)[1].rsplit("\n", 1)[0].strip()

    for hidden, clean in [
        ("pdf-white_text", "pdf-clean"),
        ("pdf-metadata", "pdf-clean"),
        ("chat-tag_characters", "chat-clean"),
    ]:
        assert evidence(hidden, 3) == evidence(clean, 2)


def test_markers_differ_between_requests(requests):
    tags = [r.user.split("\n", 1)[0] for r in requests if r.protection >= 2]
    assert len(set(tags)) == len(tags)


def test_same_files_give_the_same_requests(folder, requests):
    assert build_requests(load_cases(folder / "cases.jsonl")) == requests


def test_first_third_of_the_run_covers_every_case(requests):
    assert [r.seed for r in requests] == [1] * 27 + [2] * 27 + [3] * 27
