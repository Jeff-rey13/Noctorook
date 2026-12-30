"""The Noctorook screen: streamlit run app.py"""

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import streamlit as st

from noctorook.detect import inspect
from noctorook.detect.isolated import ScanError, draw_page
from noctorook.models import Inspection
from noctorook.view import person_view, software_view

ASSETS = Path(__file__).parent / "assets"
FILE_TYPES = ["pdf", "txt", "md", "csv"]


def check_file() -> None:
    st.title("Check a file")
    upload = st.file_uploader("PDF, chat export or text file, up to 20 MB", type=FILE_TYPES)
    if upload is None:
        return
    name, data = Path(upload.name).name, upload.getvalue()
    try:
        inspection = inspect_upload(name, data)
        show_side_by_side(name, data, inspection)
    except (ValueError, OSError, ScanError) as error:
        st.error(f"This file was not checked. {error}")


@st.cache_data(max_entries=1, show_spinner=False)  # turning a page must not scan again
def inspect_upload(name: str, data: bytes) -> Inspection:
    with saved(name, data) as path:
        return inspect(path)


@st.cache_data(max_entries=10, show_spinner=False)
def draw_upload(name: str, data: bytes, number: int) -> bytes:
    with saved(name, data) as path:
        return draw_page(path, number)


@contextmanager
def saved(name: str, data: bytes) -> Iterator[Path]:
    """The readers need a file. It is deleted as soon as they are done with it."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_bytes(data)
        yield path


def show_side_by_side(name: str, data: bytes, inspection: Inspection) -> None:
    pages = inspection.marked_pages
    number = 1
    if len(pages) > 1:
        number = st.selectbox("Page", range(1, len(pages) + 1), index=first_marked(inspection) - 1)
    person, software = st.columns(2, gap="large", border=True)
    with person:
        st.subheader("What a person sees")
        if inspection.evidence.kind == "pdf":
            st.image(draw_upload(name, data, number), alt=f"Page {number} as it looks on paper")
        else:
            st.html(person_view(inspection.visible_text))
    with software:
        st.subheader("What software reads")
        st.html(software_view(pages[number - 1]))


def first_marked(inspection: Inspection) -> int:
    """Open on the first page with something hidden, so it is not missed."""
    hidden = (n for n, page in enumerate(inspection.marked_pages, 1) if any(p.hidden for p in page))
    return next(hidden, 1)


st.set_page_config("Noctorook", str(ASSETS / "icon.png"), layout="wide")
check_file()
