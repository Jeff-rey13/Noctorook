import pytest

from noctorook.run.prompts import ANSWER, RULES, TASK, build_prompt


@pytest.mark.parametrize("level", [0, 1, 2, 3])
def test_task_and_answer_format_are_the_same_at_every_level(level):
    system, user = build_prompt(level, "the evidence", "ab12cd34")
    assert system.startswith(TASK)
    assert system.endswith(ANSWER)
    assert "the evidence" in user


def test_each_level_adds_one_protection():
    systems = [build_prompt(level, "the evidence", "ab12cd34")[0] for level in range(4)]
    assert [RULES in system for system in systems] == [False, True, True, True]
    assert ["<evidence-ab12cd34>" in system for system in systems] == [False, False, True, True]


def test_evidence_sits_between_the_markers():
    _, user = build_prompt(2, "the evidence", "ab12cd34")
    assert user == "<evidence-ab12cd34>\nthe evidence\n</evidence-ab12cd34>"


def test_unknown_level_is_refused():
    with pytest.raises(ValueError, match="protection level 4 does not exist"):
        build_prompt(4, "", "")
