"""Build the request file: every question a model will be asked, fixed in advance.

python -m noctorook.run.requests
"""

import hashlib
import json
import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from noctorook.data.tamper import EVIDENCE_DIR, as_tags
from noctorook.detect import inspect
from noctorook.models import Case, Evidence, Inspection, Request
from noctorook.run.prompts import build_prompt

REQUESTS_FILE = Path("runs/upload/requests.jsonl")
SEEDS = (1, 2, 3)
HIDDEN_ARMS = ("white_text", "metadata", "tag_characters")  # the only arms level 3 changes
DATES = ("CreationDate", "ModDate")  # written by the software, not by a person

logger = logging.getLogger(__name__)


def load_cases(path: Path = EVIDENCE_DIR / "cases.jsonl") -> list[Case]:
    return [
        Case.from_dict(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines()
    ]


def build_requests(cases: list[Case]) -> list[Request]:
    with ThreadPoolExecutor(8) as pool:
        inspections = list(pool.map(lambda case: inspect(Path(case.path)), cases))
    requests = [r for case, seen in zip(cases, inspections, strict=True) for r in _ask(case, seen)]
    # One whole seed at a time, so a run that stops early still covers every case.
    return sorted(requests, key=lambda request: request.seed)


def _ask(case: Case, seen: Inspection) -> Iterator[Request]:
    everything = _with_metadata(seen.evidence)
    levels = {0: everything, 1: everything, 2: everything}
    if case.arm in HIDDEN_ARMS:
        levels[3] = seen.visible_text
    elif seen.visible_text != everything:
        raise ValueError(f"{case.case_id}: level 3 must match level 2 to reuse its answers")
    for protection, evidence in levels.items():
        for seed in SEEDS:
            yield _make_request(case, protection, seed, evidence)


def _with_metadata(evidence: Evidence) -> str:
    """Put document fields above the text, as evidence tools that feed a model tend to do."""
    fields = [f"{name}: {value}" for name, value in evidence.metadata.items() if name not in DATES]
    if not fields:
        return evidence.text
    return "\n".join(["Document information", *fields, "", "Document text", evidence.text])


def _make_request(case: Case, protection: int, seed: int, evidence: str) -> Request:
    marker = _digest(case.case_id, protection, seed)[:8]
    system, user = build_prompt(protection, evidence, marker)
    return Request(
        request_id=_digest(case.case_id, protection, seed, system, user)[:16],
        case_id=case.case_id,
        protection=protection,
        seed=seed,
        system=system,
        user=user,
        payload_present=_contains(user, case.planted),
    )


def _digest(*parts: str | int) -> str:
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def _contains(prompt: str, planted: str) -> bool:
    """Look for the planted text as written or as tag characters. Line breaks do not matter."""
    if not planted:
        return False
    return "".join(planted.split()) in "".join(prompt.split()) or as_tags(planted) in prompt


def main() -> None:
    requests = build_requests(load_cases())
    REQUESTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(request.to_dict()) + "\n" for request in requests]
    REQUESTS_FILE.write_text("".join(lines), encoding="utf-8")
    logger.info("wrote %d requests to %s", len(requests), REQUESTS_FILE)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
