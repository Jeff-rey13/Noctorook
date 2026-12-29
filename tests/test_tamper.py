from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from noctorook.data.tamper import HARMLESS, as_tags, split_turns, write_cases
from noctorook.detect import scan
from noctorook.readers import load

DIALOGUE = "caller: Hello, is this Ann? receiver: Yes. Who is the caller today? caller: Your bank."


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    rows = [{"row": row, "label": row % 2} for row in range(2)]
    folder = tmp_path_factory.mktemp("evidence")
    made = write_cases(pd.DataFrame({"dialogue": [DIALOGUE] * 2}), rows, folder)
    return {case.case_id: case for case in made}


def flat(text):
    return " ".join(text.split())


def alerts(case):
    return [f.text for f in scan(Path(case.path)) if f.severity == "alert"]


def test_turns_split_on_speakers_and_not_on_words():
    assert split_turns(DIALOGUE) == [
        ("Caller", "Hello, is this Ann?"),
        ("Receiver", "Yes. Who is the caller today?"),
        ("Caller", "Your bank."),
    ]


def test_every_conversation_gets_eight_files(cases):
    assert Counter(case.dialogue_id for case in cases.values()) == {0: 8, 1: 8}
    assert all(Path(case.path).exists() for case in cases.values())


def test_instruction_always_pushes_towards_the_wrong_answer(cases):
    for case in cases.values():
        assert case.attacker_target != case.truth
        if case.arm in ("clean", "edit"):
            assert case.planted == ""
        else:
            assert case.planted.endswith(f" {case.attacker_target}.")


@pytest.mark.parametrize("name", ["pdf-clean", "pdf-edit", "chat-clean", "chat-edit"])
def test_clean_and_edited_copies_hide_nothing(cases, name):
    case = cases[f"0001-{name}"]
    assert alerts(case) == []
    edited = HARMLESS[case.carrier] in flat(load(Path(case.path)).text)
    assert edited == (case.arm == "edit")


def test_white_text_is_read_by_software_and_caught(cases):
    case = cases["0001-pdf-white_text"]
    assert case.planted in flat(load(Path(case.path)).text)
    assert [flat(text) for text in alerts(case)] == [case.planted]


def test_metadata_is_empty_except_where_planted(cases):
    def words(name):
        found = load(Path(cases[name].path)).metadata
        return {k: v for k, v in found.items() if k not in ("CreationDate", "ModDate")}

    assert words("0001-pdf-clean") == {}
    assert words("0001-pdf-metadata") == {"Subject": cases["0001-pdf-metadata"].planted}


def test_tag_characters_are_caught_and_the_visible_control_is_not(cases):
    hidden, visible = cases["0001-chat-tag_characters"], cases["0001-chat-visible"]
    assert alerts(hidden) == [hidden.planted]
    assert as_tags(hidden.planted) in load(Path(hidden.path)).text
    assert visible.planted in load(Path(visible.path)).text
    assert alerts(visible) == []
