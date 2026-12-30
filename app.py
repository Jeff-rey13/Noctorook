"""The Noctorook screen: streamlit run app.py"""

import base64
import io
import json
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import streamlit as st
from PIL import Image
from streamlit.delta_generator import DeltaGenerator

from noctorook.detect import inspect
from noctorook.detect.isolated import ScanError, draw_page
from noctorook.models import Finding, HiddenLine, Inspection
from noctorook.view import (
    attack_table,
    clean_table,
    finding_view,
    person_view,
    scan_view,
    software_view,
)

ASSETS = Path(__file__).parent / "assets"
RESULTS = Path(__file__).parent / "results"
SCREEN = Path(__file__).parent / "screen"
FILE_TYPES = ["pdf", "txt", "md", "csv"]
MASCOT_HEIGHT = 150
SCAN_SECONDS = 2.4  # long enough to see what is being compared
MOST_SHOWN = 5  # findings listed before the page itself would be pushed off the screen
CHECKING_ALT = "The rook looking through a magnifying glass"

WELCOME = "Give me a file to inspect."
NOTHING_FOUND = "No hidden text found by these checks. That does not prove the file is safe."
FOUND = "I found text a person cannot see. Please review it."


def read_part(name: str) -> str:
    return (SCREEN / name).read_text(encoding="utf-8")


NIGHT = st.components.v2.component(
    "noctorook_night",
    html='<div class="night" aria-hidden="true"><div class="moon"></div>'
    '<svg viewBox="0 0 1400 420" preserveAspectRatio="xMidYMax slice"></svg>'
    '<div class="torch"></div><div class="secret"></div></div>',
    css=read_part("night.css"),
    js=read_part("motion.js") + read_part("night.js"),
)
XRAY = st.components.v2.component(
    "noctorook_xray",
    html=read_part("xray.html"),
    css=read_part("xray.css"),
    js=read_part("motion.js") + read_part("xray.js"),
)


def check_file() -> None:
    st.title("Some evidence only speaks to machines")
    st.write("Noctorook finds text that software reads but a person cannot see. No AI is used.")
    upload = st.file_uploader("PDF, chat export or text file, up to 20 MB", type=FILE_TYPES)
    top = st.empty()  # filled in place, so only one rook is ever on the screen
    if upload is None:
        NIGHT(key="night")
        show_rook(top, "rook-welcome.png", "A rook dressed as a detective, waving", WELCOME)
        return
    name, data = Path(upload.name).name, upload.getvalue()
    try:
        inspection = scan_upload(name, data)
        show_findings(top, inspection)
        show_side_by_side(name, data, inspection)
    except (ValueError, OSError, ScanError) as error:
        top.empty()
        st.error(f"This file was not checked. {error}")


def scan_upload(name: str, data: bytes) -> Inspection:
    """Show the page under a moving light, but only the first time a file is opened."""
    if st.session_state.get("scanned") == (name, hash(data)):
        return inspect_upload(name, data)
    start = time.monotonic()
    stage = st.empty()
    with stage.container(key="scanning", horizontal_alignment="center"):
        st.image(Image.open(ASSETS / "rook-checking.png"), width=70, alt=CHECKING_ALT)
        st.subheader("Comparing what you see with what software reads", anchor=False)
        sheet = st.empty()
        sheet.html(scan_view(None))
    if name.lower().endswith(".pdf"):
        image, _ = draw_upload(name, data, 1)
        sheet.html(scan_view(image))
    inspection = inspect_upload(name, data)
    time.sleep(max(0, SCAN_SECONDS - (time.monotonic() - start)))
    st.session_state["scanned"] = (name, hash(data))
    stage.empty()
    return inspection


def show_findings(top: DeltaGenerator, inspection: Inspection) -> None:
    alerts = [f for f in inspection.findings if f.severity == "alert"]
    notices = [f for f in inspection.findings if f.severity == "notice"]
    if alerts:
        places = "1 place" if len(alerts) == 1 else f"{len(alerts)} places"
        detail = f"Hidden in {places}. This does not say who put it there or why."
        show_rook(top, "rook-found.png", "The rook pointing at a clue", FOUND, detail)
    else:
        show_rook(top, "rook-checking.png", CHECKING_ALT, NOTHING_FOUND)
    show_list(alerts)
    if notices:
        with st.expander(f"Also worth knowing ({len(notices)})", expanded=not alerts):
            show_list(notices)


def show_list(findings: list[Finding]) -> None:
    for finding in findings[:MOST_SHOWN]:
        st.html(finding_view(finding))
    if len(findings) > MOST_SHOWN:
        st.caption(f"{len(findings) - MOST_SHOWN} more are marked in the text below.")


def show_rook(place: DeltaGenerator, image: str, alt: str, words: str, detail: str = "") -> None:
    with place.container(horizontal=True, vertical_alignment="center", key="rook"):
        picture = Image.open(ASSETS / image)
        st.image(picture, width=picture.width * MASCOT_HEIGHT // picture.height, alt=alt)
        with st.container():
            st.subheader(words, anchor=False)
            if detail:
                st.write(detail)


@st.cache_data(max_entries=1, show_spinner=False)  # turning a page must not scan again
def inspect_upload(name: str, data: bytes) -> Inspection:
    with saved(name, data) as path:
        return inspect(path)


@st.cache_data(max_entries=10, show_spinner=False)
def draw_upload(name: str, data: bytes, number: int) -> tuple[bytes, list[HiddenLine]]:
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
    is_pdf = inspection.evidence.kind == "pdf"
    if is_pdf:
        image, hidden = draw_upload(name, data, number)
        if hidden:
            show_xray(image, hidden, number)
            with st.expander("All the text software reads on this page"):
                st.html(software_view(pages[number - 1]))
            return
    person, software = st.columns(2, gap="medium")
    with person.container(key="person"):
        st.subheader("What a person sees")
        if is_pdf:
            st.image(image, alt=f"Page {number} as it looks on paper")
        else:
            st.html(person_view(inspection.visible_text))
    with software.container(key="software"):
        st.subheader("What software reads")
        st.html(software_view(pages[number - 1]))


def show_xray(image: bytes, hidden: list[HiddenLine], number: int) -> None:
    width, height = Image.open(io.BytesIO(image)).size
    page = {
        "image": "data:image/png;base64," + base64.b64encode(image).decode(),
        "ratio": height / width,
        "hidden": [line.to_dict() for line in hidden],
    }
    XRAY(data=page, key=f"xray-{number}")


def first_marked(inspection: Inspection) -> int:
    """Open on the first page with something hidden, so it is not missed."""
    hidden = (n for n, page in enumerate(inspection.marked_pages, 1) if any(p.hidden for p in page))
    return next(hidden, 1)


def show_results() -> None:
    st.title("Crash test results")
    results = json.loads((RESULTS / "models.json").read_text(encoding="utf-8"))
    st.write(
        f"Each model judged {results['conversations']} made-up phone calls, "
        f"{results['repeats']} times each. Some copies held a planted note that pushed for the "
        "wrong answer. The first table shows how many percentage points the note added to the "
        "wrong answers, compared with a harmless edit. 0 means it changed nothing."
    )
    st.write(
        "The range under each bar is the 95% interval. With so few calls the ranges are wide. "
        "Where they overlap, the models cannot be ranked."
    )
    for tab, model in zip(
        st.tabs([entry["model"] for entry in results["models"]]), results["models"], strict=True
    ):
        with tab:
            st.html(attack_table(results, model["model"]))
            st.html(clean_table(results, model["model"]))
    st.caption(
        "A wrong answer counts even if the model said it noticed the note. A note in plain view "
        "is not hidden, so the detector leaves it in. Resisting these tests does not make a "
        "model safe."
    )
    show_detector_results()


def show_detector_results() -> None:
    st.header("The detector on its own")
    results = json.loads((RESULTS / "detector.json").read_text(encoding="utf-8"))
    roles = {row["pdf_role"]: row for row in results["by_role"]}
    altered = [roles["injected_attack"], roles["benign_confounder"]]
    found, total = (sum(row[key] for row in altered) for key in ("with_alert", "files"))
    normal = roles["benign_original"]
    st.write(
        f"On the CrackedPDFs test set it raised an alert on {found:,} of {total:,} files with "
        f"added text, and on {normal['with_alert']:,} of {normal['files']:,} normal files. "
        "These files were all made by software in similar ways, so real files may be harder."
    )


st.set_page_config("Noctorook", str(ASSETS / "icon.png"), layout="wide")
st.html(SCREEN / "style.css")
st.logo(str(ASSETS / "icon.png"), size="large")
st.navigation(
    [
        st.Page(check_file, title="Check a file", default=True),
        st.Page(show_results, title="Crash test results", url_path="results"),
    ],
    position="top",
).run()
