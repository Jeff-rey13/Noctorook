"""Pick a reader from the file type."""

from pathlib import Path

from noctorook.models import Evidence
from noctorook.readers.chat import load_chat
from noctorook.readers.pdf import load_pdf

READERS = {".pdf": load_pdf, ".txt": load_chat, ".md": load_chat, ".csv": load_chat}
OFFICE = {".doc", ".docx", ".odt", ".rtf", ".ppt", ".pptx", ".xls", ".xlsx"}
MAX_MEGABYTES = 20


def load(path: Path) -> Evidence:
    if path.suffix.lower() in OFFICE:
        raise ValueError(
            f"{path.name} is an Office file, save it as a PDF first. That usually leaves out "
            "comments and text marked as hidden, so look for those in the original"
        )
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        supported = ", ".join(sorted(READERS))
        raise ValueError(f"{path.name} is not a supported file type, use one of: {supported}")
    megabytes = path.stat().st_size / 1_000_000
    if megabytes > MAX_MEGABYTES:
        raise ValueError(f"{path.name} is {megabytes:.1f} MB, the limit is {MAX_MEGABYTES} MB")
    return reader(path)
