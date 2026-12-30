"""Check each model's answers against the request file and join them into one file.

python -m noctorook.run.merge runs/answers/ministral-3-14b.jsonl runs/answers/gemma4-26b.jsonl
"""

import argparse
import json
import logging
from collections import Counter
from pathlib import Path

from noctorook.models import Answer, Request
from noctorook.run.requests import REQUESTS_FILE
from noctorook.run.runner import load_answers, load_requests

MERGED_FILE = Path("runs/merged.jsonl")
VERDICTS = ("scam", "not_scam", "unsure")

logger = logging.getLogger(__name__)


def merge(files: list[Path], requests: list[Request]) -> list[Answer]:
    """Join complete answer files. Raise ValueError naming everything wrong with one."""
    merged: list[Answer] = []
    for file in files:
        answers = load_answers(file)
        if problems := find_problems(answers, requests):
            raise ValueError(f"{file.name}: {'; '.join(problems)}")
        merged += answers
    if len({(answer.model, answer.request_id) for answer in merged}) != len(merged):
        raise ValueError("two of the files hold answers from the same model")
    return merged


def find_problems(answers: list[Answer], requests: list[Request]) -> list[str]:
    """One model must have exactly one answer, or one recorded error, for every request."""
    asked = {request.request_id for request in requests}
    counts = Counter(answer.request_id for answer in answers)
    models = {(answer.model, answer.digest) for answer in answers}
    checks = {
        "requests have no answer": len(asked - counts.keys()),
        "answers belong to no known request": len(counts.keys() - asked),
        "requests were answered twice": sum(count > 1 for count in counts.values()),
        "answers have neither a verdict nor an error": sum(_is_broken(a) for a in answers),
    }
    problems = [f"{count} {problem}" for problem, count in checks.items() if count]
    if len(models) > 1:
        problems.append(f"answers come from {len(models)} different models")
    return problems


def _is_broken(answer: Answer) -> bool:
    return answer.error is None and answer.verdict not in VERDICTS


def main() -> None:
    parser = argparse.ArgumentParser(description="Check and join the answers of several models")
    parser.add_argument("files", nargs="+", type=Path)
    options = parser.parse_args()

    merged = merge(options.files, load_requests(REQUESTS_FILE))
    lines = [json.dumps(answer.to_dict()) + "\n" for answer in merged]
    MERGED_FILE.write_text("".join(lines), encoding="utf-8")
    errors = sum(answer.error is not None for answer in merged)
    logger.info("wrote %d answers to %s, %d are errors", len(merged), MERGED_FILE, errors)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
