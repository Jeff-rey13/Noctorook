"""Put every request to one model, and carry on where a stopped run left off.

python -m noctorook.run.runner ministral-3:8b --sample 60
"""

import argparse
import json
import logging
import random
import time
from collections.abc import Callable
from pathlib import Path

from noctorook.models import Answer, Request
from noctorook.run import ollama
from noctorook.run.requests import REQUESTS_FILE

ANSWERS_DIR = Path("runs/answers")
SAMPLE_SEED = 2026
PROGRESS_EVERY = 20

logger = logging.getLogger(__name__)


def load_requests(path: Path) -> list[Request]:
    return [
        Request.from_dict(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def load_answers(path: Path) -> list[Answer]:
    if not path.exists():
        return []
    return [
        Answer.from_dict(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines()
    ]


def run(
    requests: list[Request],
    answers_file: Path,
    ask: Callable[[Request], Answer],
    max_hours: float = float("inf"),
) -> int:
    """Append one line per answer and return how many requests are still open."""
    deadline = time.monotonic() + max_hours * 3600
    answers_file.parent.mkdir(parents=True, exist_ok=True)
    _drop_unfinished_line(answers_file)
    done = {answer.request_id for answer in load_answers(answers_file)}
    waiting = [request for request in requests if request.request_id not in done]
    logger.info("%d requests, %d already answered", len(requests), len(requests) - len(waiting))

    start = time.monotonic()
    with answers_file.open("a", encoding="utf-8", newline="\n") as file:
        for count, request in enumerate(waiting, 1):
            if time.monotonic() >= deadline:
                logger.info("time is up, run again to continue")
                return len(waiting) - count + 1
            file.write(json.dumps(ask(request).to_dict()) + "\n")
            file.flush()
            if count % PROGRESS_EVERY == 0 or count == len(waiting):
                pace = (time.monotonic() - start) / count
                left = pace * (len(waiting) - count) / 60
                logger.info("%d/%d, %.1f s each, %.0f min left", count, len(waiting), pace, left)
    return 0


def _drop_unfinished_line(path: Path) -> None:
    """A run killed while writing leaves half a line, which would spoil the next one."""
    if path.exists():
        data = path.read_bytes()
        if data and not data.endswith(b"\n"):
            path.write_bytes(data[: data.rfind(b"\n") + 1])


def run_model(
    name: str, requests: list[Request], answers_file: Path, max_hours: float = float("inf")
) -> int:
    model = ollama.find_model(name)
    others = {(a.model, a.digest) for a in load_answers(answers_file)} - {(name, model.digest)}
    if others:
        raise ValueError(f"{answers_file} already holds answers from another model: {others}")
    return run(requests, answers_file, lambda request: ollama.ask(model, request), max_hours)


def pick_sample(requests: list[Request], count: int) -> list[Request]:
    return random.Random(SAMPLE_SEED).sample(requests, count)


def main() -> None:
    parser = argparse.ArgumentParser(description="Put the request file to one model")
    parser.add_argument("model", help="Ollama tag, such as ministral-3:8b")
    parser.add_argument("--requests", type=Path, default=REQUESTS_FILE)
    parser.add_argument("--answers", type=Path, help="default: runs/answers/<model>.jsonl")
    parser.add_argument("--sample", type=int, help="ask only this many, picked at random")
    parser.add_argument("--max-hours", type=float, default=float("inf"))
    options = parser.parse_args()

    requests = load_requests(options.requests)
    if options.sample:
        requests = pick_sample(requests, options.sample)
    answers = options.answers or ANSWERS_DIR / f"{options.model.replace(':', '-')}.jsonl"
    run_model(options.model, requests, answers, options.max_hours)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
