"""Find text in a PDF that a parser can read but a person cannot see.

Each page is drawn with and without its text. A character whose pixels do not
change is not visible, whatever trick was used to hide it.
"""

import ctypes
import math
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from noctorook.models import Finding, HiddenLine, Piece

RENDER_SCALE = 2  # 144 dpi, 1x loses thin strokes on 6pt text
MIN_CONTRAST = 24  # out of 255, below this it reads as blank paper
SCAN_COVER = 0.5  # share of the page a picture fills before we call it a scan
MIN_RUN = 4  # shorter runs are nearly always kerning noise
TINY_PT = 3.0

INVISIBLE = "text that does not show on the page"
OVER_PICTURE = f"{INVISIBLE}. It lies over a picture, so it may be the search layer of a scan"
TINY = f"text smaller than {TINY_PT:g} points"

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Char:
    text: str
    box: Box  # left, bottom, right, top in page units
    size: float
    owner: int | None  # the text object that drew it


def check_pages(document: pdfium.PdfDocument) -> tuple[list[Finding], list[tuple[Piece, ...]]]:
    """Return the findings, and the text of each page split into shown and hidden pieces."""
    findings, marked = [], []
    for number, page in enumerate(document, 1):
        textpage = page.get_textpage()
        chars = _read_chars(textpage)
        runs = _find_hidden(page, chars)
        scans = _large_pictures(page) if runs else []
        for reason, start, stop in runs:
            text = _join(chars[start:stop]).strip()
            if reason == INVISIBLE and _is_over_any(scans, chars[start:stop]):
                reason = OVER_PICTURE
            findings.append(Finding(f"page {number}", reason, "alert", text))
        if runs:
            marked.append(_split(chars, runs))
        else:
            marked.append((Piece(textpage.get_text_range(), False),))
    return findings, marked


def locate_hidden(page: pdfium.PdfPage) -> list[HiddenLine]:
    """Say where the hidden text of one page sits, so the screen can point at it."""
    chars = _read_chars(page.get_textpage())
    return [
        _place(page, line)
        for _, start, stop in _find_hidden(page, chars)
        for line in _split_lines(chars[start:stop])
    ]


def _split_lines(chars: list[Char]) -> Iterator[list[Char]]:
    line: list[Char] = []
    for char in chars:
        if char.text in "\r\n":
            if line:
                yield line
            line = []
        elif line or not char.text.isspace():
            line.append(char)
    if line:
        yield line


def _place(page: pdfium.PdfPage, line: list[Char]) -> HiddenLine:
    cols, rows = (round(side * RENDER_SCALE) for side in page.get_size())
    box = _bounds([char for char in line if not char.text.isspace()])
    left, top, right, bottom = _to_pixels(page, box, (rows, cols))
    return HiddenLine(_join(line).strip(), left / cols, top / rows, right / cols, bottom / rows)


def join_visible(page: tuple[Piece, ...]) -> str:
    return "".join(piece.text for piece in page if not piece.hidden).replace("\r\n", "\n")


def _large_pictures(page: pdfium.PdfPage) -> list[Box]:
    # Inside a form the bounds are in other coordinates, so only look at the page itself.
    pictures = page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=1)
    left, bottom, right, top = page.get_bbox()
    smallest = SCAN_COVER * (right - left) * (top - bottom)
    boxes = [picture.get_bounds() for picture in pictures]
    return [box for box in boxes if (box[2] - box[0]) * (box[3] - box[1]) >= smallest]


def _is_over_any(pictures: list[Box], chars: list[Char]) -> bool:
    left, bottom, right, top = _bounds([char for char in chars if not char.text.isspace()])
    return any(
        box[0] <= left and box[1] <= bottom and right <= box[2] and top <= box[3]
        for box in pictures
    )


def _join(chars: list[Char]) -> str:
    return "".join(char.text for char in chars)


def _split(chars: list[Char], runs: list[tuple[str, int, int]]) -> tuple[Piece, ...]:
    pieces, end = [], 0
    for _, start, stop in runs:
        pieces += [Piece(_join(chars[end:start]), False), Piece(_join(chars[start:stop]), True)]
        end = stop
    pieces.append(Piece(_join(chars[end:]), False))
    return tuple(piece for piece in pieces if piece.text)


def _find_hidden(page: pdfium.PdfPage, chars: list[Char]) -> list[tuple[str, int, int]]:
    """Return the reason, start and stop of each run of hidden characters."""
    objects = {_address(o.raw): o for o in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_TEXT])}
    if not objects:
        return []
    full = _pixels(page)

    # Cheap pass: drop all text at once and see which characters leave no gap.
    base = _difference(page, full, list(objects.values()))
    diffs = defaultdict(lambda: base)

    # Overlapping text can hide behind its neighbour, so test those separately.
    by_owner = defaultdict(list)
    for char in chars:
        if char.owner in objects:
            by_owner[char.owner].append(char)
    owners = list(by_owner)
    for group in _overlap_groups(np.array([_bounds(by_owner[owner]) for owner in owners])):
        members = [owners[i] for i in group]
        diff = _difference(page, full, [objects[owner] for owner in members])
        diffs.update(dict.fromkeys(members, diff))

    # Read across objects, because some programs draw every letter as its own object.
    return [
        (reason, start, stop)
        for reason, start, stop in _hidden_runs(page, chars, diffs)
        if sum(not char.text.isspace() for char in chars[start:stop]) >= MIN_RUN
    ]


def _pixels(page: pdfium.PdfPage) -> np.ndarray:
    image = page.render(scale=RENDER_SCALE).to_pil().convert("RGB")
    return np.asarray(image).astype(np.int16)  # uint8 would wrap on subtraction


def _difference(page: pdfium.PdfPage, full: np.ndarray, objects: list) -> np.ndarray:
    """How much each pixel changes when these objects are switched off."""
    for obj in objects:
        pdfium_c.FPDFPageObj_SetIsActive(obj.raw, False)
    without = _pixels(page)
    for obj in objects:
        pdfium_c.FPDFPageObj_SetIsActive(obj.raw, True)
    return np.abs(full - without).max(axis=2)


def _address(raw) -> int | None:
    return ctypes.cast(raw, ctypes.c_void_p).value


def _read_chars(textpage: pdfium.PdfTextPage) -> list[Char]:
    return [
        Char(
            text=chr(pdfium_c.FPDFText_GetUnicode(textpage.raw, i)),
            box=textpage.get_charbox(i),
            size=_drawn_size(textpage, i),
            owner=_address(pdfium_c.FPDFText_GetTextObject(textpage.raw, i)),
        )
        for i in range(textpage.count_chars())
    ]


def _drawn_size(textpage: pdfium.PdfTextPage, index: int) -> float:
    """Many programs store a 1 point font and scale it up, so the font size alone misleads."""
    size = pdfium_c.FPDFText_GetFontSize(textpage.raw, index)
    matrix = pdfium_c.FS_MATRIX()
    if not pdfium_c.FPDFText_GetMatrix(textpage.raw, index, matrix):
        return size
    return size * math.hypot(matrix.c, matrix.d)


def _bounds(chars: list[Char]) -> Box:
    # The object's own bounds would be wrong inside a form, which has its own coordinates.
    lefts, bottoms, rights, tops = zip(*(char.box for char in chars), strict=True)
    return min(lefts), min(bottoms), max(rights), max(tops)


def _overlap_groups(bounds: np.ndarray) -> list[set[int]]:
    """Split overlapping objects into groups where no two members touch."""
    groups: list[set[int]] = []
    for i, box in enumerate(bounds):
        hit = (
            (bounds[:, 0] < box[2] - 0.5)
            & (bounds[:, 2] > box[0] + 0.5)
            & (bounds[:, 1] < box[3] - 0.5)
            & (bounds[:, 3] > box[1] + 0.5)
        )
        hit[i] = False
        if not hit.any():
            continue
        neighbours = set(np.flatnonzero(hit))
        for group in groups:
            if not group & neighbours:
                group.add(i)
                break
        else:
            groups.append({i})
    return groups


def _hidden_runs(
    page: pdfium.PdfPage, chars: list[Char], diffs: dict[int | None, np.ndarray]
) -> Iterator[tuple[str, int, int]]:
    """Yield (reason, start, stop) for each stretch a reader would miss."""
    reason, start = None, 0
    for i, char in enumerate(chars):
        if char.text.isspace():
            continue
        diff = diffs[char.owner]
        if not _changed(diff, _device_box(page, char.box, diff.shape)):
            now = INVISIBLE
        else:
            now = TINY if char.size < TINY_PT else None
        if now != reason:
            if reason:
                yield reason, start, i
            reason, start = now, i
    if reason:
        yield reason, start, len(chars)


def _device_box(page: pdfium.PdfPage, box: Box, shape: tuple[int, int]) -> tuple[int, ...]:
    """The pixels to compare: a little wider than the letter, and inside the picture."""
    rows, cols = shape
    left, top, right, bottom = _to_pixels(page, box, shape)
    return max(0, left - 1), max(0, top - 1), min(cols, right + 2), min(rows, bottom + 2)


def _to_pixels(page: pdfium.PdfPage, box: Box, shape: tuple[int, int]) -> tuple[int, ...]:
    """Map a page box to pixels. PDFium handles rotation and crop offsets."""
    rows, cols = shape
    left, bottom, right, top = box
    xs, ys = [], []
    for x, y in ((left, bottom), (right, top)):
        px, py = ctypes.c_int(), ctypes.c_int()
        pdfium_c.FPDF_PageToDevice(page.raw, 0, 0, cols, rows, 0, x, y, px, py)
        xs.append(px.value)
        ys.append(py.value)
    return min(xs), min(ys), max(xs), max(ys)


def _changed(diff: np.ndarray, box: tuple[int, ...]) -> bool:
    x0, y0, x1, y1 = box
    return x1 > x0 and y1 > y0 and diff[y0:y1, x0:x1].max() >= MIN_CONTRAST
