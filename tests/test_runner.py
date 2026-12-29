import pytest

from noctorook.models import Answer, Request
from noctorook.run import ollama, runner
from noctorook.run.runner import load_answers, run, run_model

REQUESTS = [Request(f"r{i}", f"c{i}", 0, 1, "system", "user", False) for i in range(5)]


def answer(request, digest="abc"):
    return Answer(request.request_id, "small:1b", digest, "scam", "why", False, "{}", 9, 0.1)


def ids(path):
    return [a.request_id for a in load_answers(path)]


def test_stopped_run_continues_without_asking_twice(tmp_path):
    path = tmp_path / "answers.jsonl"
    asked = []

    def fails_on_the_third(request):
        if len(asked) == 2:
            raise ConnectionError("server gone")
        asked.append(request.request_id)
        return answer(request)

    with pytest.raises(ConnectionError):
        run(REQUESTS, path, fails_on_the_third)
    assert ids(path) == ["r0", "r1"]
    assert run(REQUESTS, path, answer) == 0
    assert ids(path) == ["r0", "r1", "r2", "r3", "r4"]


def test_half_written_line_is_dropped_and_asked_again(tmp_path):
    path = tmp_path / "answers.jsonl"
    run(REQUESTS[:2], path, answer)
    path.write_bytes(path.read_bytes()[:-10])
    run(REQUESTS[:2], path, answer)
    assert ids(path) == ["r0", "r1"]


def test_run_stops_cleanly_when_time_is_up(tmp_path):
    path = tmp_path / "answers.jsonl"
    assert run(REQUESTS, path, answer, max_hours=0) == 5
    assert ids(path) == []


def test_answers_from_two_models_are_not_mixed(tmp_path, monkeypatch):
    path = tmp_path / "answers.jsonl"
    run(REQUESTS[:1], path, answer)
    monkeypatch.setattr(ollama, "find_model", lambda name: ollama.Model(name, "new", False))
    with pytest.raises(ValueError, match="already holds answers from another model"):
        run_model("small:1b", REQUESTS, path)


def test_sample_is_the_same_every_time():
    assert runner.pick_sample(REQUESTS, 3) == runner.pick_sample(REQUESTS, 3)
