import json
from dataclasses import FrozenInstanceError

import pytest

from noctorook.models import Answer, Case, Evidence, Finding, Inspection, Piece, Request

RECORDS = [
    Evidence("a.pdf", "ab12", "pdf", "one\ntwo", {"Title": "Report"}, ("one", "two")),
    Inspection(
        Evidence("a.txt", "ab12", "chat", "hi", {}, ()),
        (Finding("line 1", "r", "alert", "x"),),
        "hi",
        ((Piece("hi", False), Piece("x", True)),),
    ),
    Finding("line 14", "invisible tag characters", "alert", "hidden words"),
    Case("c1", 7, "scam", "chat", "clean", "not_scam", "", "c1.txt"),
    Request("r1", "c1", 2, 1, "rules", "evidence", False),
    Answer("r1", "some-model", "ff00", "scam", "asks for money", False, "{}", 120, 1.5),
    Answer("r2", "some-model", "ff00", None, None, None, "", None, 0.1, "timed out"),
]


@pytest.mark.parametrize("record", RECORDS, ids=lambda r: type(r).__name__)
def test_record_survives_a_json_round_trip(record):
    data = json.loads(json.dumps(record.to_dict()))
    assert type(record).from_dict(data) == record


def test_records_cannot_be_changed():
    with pytest.raises(FrozenInstanceError):
        RECORDS[2].severity = "notice"
