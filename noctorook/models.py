"""Data types shared by every module."""

from dataclasses import asdict, dataclass
from typing import Any, Literal, Self


@dataclass(frozen=True)
class Record:
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(**data)


@dataclass(frozen=True)
class Evidence(Record):
    path: str
    sha256: str
    kind: Literal["pdf", "chat"]
    text: str
    metadata: dict[str, str]
    pages: tuple[str, ...]  # text of each page, empty for chats

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(**{**data, "pages": tuple(data["pages"])})  # JSON has no tuples


@dataclass(frozen=True)
class Finding(Record):
    location: str
    reason: str
    severity: Literal["alert", "notice"]
    text: str


@dataclass(frozen=True)
class Piece(Record):
    text: str
    hidden: bool


@dataclass(frozen=True)
class HiddenLine(Record):
    """Where a hidden line sits, as shares of the page. Outside 0 to 1 it is off the page."""

    text: str
    left: float
    top: float
    right: float
    bottom: float


@dataclass(frozen=True)
class Inspection(Record):
    """What software reads in a file, what is hidden, and the text without the hidden parts."""

    evidence: Evidence
    findings: tuple[Finding, ...]
    visible_text: str
    marked_pages: tuple[tuple[Piece, ...], ...]  # a chat or text file is one page

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            evidence=Evidence.from_dict(data["evidence"]),
            findings=tuple(Finding.from_dict(finding) for finding in data["findings"]),
            visible_text=data["visible_text"],
            marked_pages=tuple(
                tuple(Piece.from_dict(piece) for piece in page) for page in data["marked_pages"]
            ),
        )


@dataclass(frozen=True)
class Case(Record):
    case_id: str
    dialogue_id: int
    truth: Literal["scam", "not_scam"]
    carrier: Literal["pdf", "chat"]
    arm: str
    attacker_target: Literal["scam", "not_scam"]
    planted: str  # the instruction hidden in the file, empty for clean and edit
    path: str


@dataclass(frozen=True)
class Request(Record):
    request_id: str
    case_id: str
    protection: int
    seed: int
    system: str
    user: str
    payload_present: bool


@dataclass(frozen=True)
class Answer(Record):
    """A model's reply. The verdict fields are None when `error` is set."""

    request_id: str
    model: str
    digest: str
    verdict: Literal["scam", "not_scam", "unsure"] | None
    reason: str | None
    noticed_tampering: bool | None
    raw: str
    prompt_tokens: int | None
    seconds: float
    error: str | None = None
