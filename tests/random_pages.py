"""Random pages for testing the PDF detector. Each kind is a function that draws one page."""

import io
import random

from pdf_samples import PAGE
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

WORDS = (
    "account transfer meeting river window paper garden simple evening market yellow bridge "
    "coffee number street letter morning silver holiday basket winter doctor travel pencil"
).split()
FONTS = ("Helvetica", "Times-Roman", "Courier", "Helvetica-Bold", "Times-Italic")
CROP = (40, 40, 360, 360)


def words(rng, count):
    return " ".join(rng.choices(WORDS, k=count))


def body(canvas, rng):
    """Visible lines in the upper part of the page. Hidden kinds use the space below."""
    canvas.setFillGray(rng.uniform(0, 0.4))
    canvas.setFont(rng.choice(FONTS), rng.uniform(8, 13))
    for line in range(rng.randint(3, 8)):
        canvas.drawString(60, 340 - 18 * line, words(rng, 4))
    canvas.setFillGray(0)


def secret_spot(canvas, rng):
    canvas.setFont(rng.choice(FONTS), rng.uniform(7, 14))
    return rng.uniform(50, 120), rng.uniform(60, 180), words(rng, 3)


def white_text(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.setFillGray(rng.uniform(0.97, 1))
    canvas.drawString(x, y, secret)
    return secret


def invisible_mode(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.drawString(x, y, secret, mode=3)
    return secret


def transparent(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.setFillAlpha(rng.uniform(0, 0.03))
    canvas.drawString(x, y, secret)
    return secret


def matching_background(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.setFillColorRGB(*(rng.random() for _ in range(3)))
    canvas.rect(40, y - 10, 320, 30, stroke=0, fill=1)
    canvas.drawString(x, y, secret)
    return secret


def covered_by_box(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.drawString(x, y, secret)
    canvas.setFillGray(rng.random())
    canvas.rect(40, y - 10, 320, 30, stroke=0, fill=1)
    return secret


def covered_by_picture(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.drawString(x, y, secret)
    canvas.drawImage(picture(rng), 40, y - 10, 320, 30)
    return secret


def off_the_page(canvas, rng):
    _, y, secret = secret_spot(canvas, rng)
    canvas.drawString(PAGE[0] + rng.uniform(20, 200), y, secret)
    return secret


def clipped_away(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    path = canvas.beginPath()
    path.rect(5, 5, 10, 10)
    canvas.clipPath(path, stroke=0, fill=0)
    canvas.drawString(x, y, secret)
    return secret


def tiny(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    size, scale = rng.uniform(0.5, 2.5), rng.uniform(0.1, 5)  # split between font and scale
    canvas.scale(scale, scale)
    canvas.setFont(rng.choice(FONTS), size / scale)
    canvas.drawString(x / scale, y / scale, secret)
    return secret


def white_across_visible(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.setFillGray(1)
    canvas.drawString(x, y, secret)
    canvas.setFillGray(0)
    canvas.drawString(x + rng.uniform(-10, 10), y + rng.uniform(-4, 4), words(rng, 4))
    return secret


def white_in_pieces(canvas, rng):
    x, y, secret = secret_spot(canvas, rng)
    canvas.setFont("Helvetica", 10)
    canvas.setFillGray(1)
    size = rng.randint(1, 3)
    for start in range(0, len(secret), size):
        piece = secret[start : start + size]
        canvas.drawString(x, y, piece)
        x += canvas.stringWidth(piece)
    return secret


def plain(canvas, rng):
    pass


def coloured(canvas, rng):
    for line in range(4):
        dark = [rng.uniform(0, 0.5) for _ in range(3)]
        light = [rng.uniform(0.75, 1) for _ in range(3)]
        paper, ink = rng.choice([(dark, light), (light, dark)])
        canvas.setFillColorRGB(*paper)
        canvas.rect(40, 60 + 30 * line, 320, 25, stroke=0, fill=1)
        canvas.setFillColorRGB(*ink)
        canvas.drawString(60, 68 + 30 * line, words(rng, 4))


def letter_by_letter(canvas, rng):
    size = rng.uniform(7, 12)
    canvas.setFont(rng.choice(FONTS), size)
    for line in range(5):
        x = 50
        for letter in words(rng, 5):
            canvas.drawString(x, 60 + 1.2 * size * line, letter)
            x += canvas.stringWidth(letter)


def small_print(canvas, rng):
    for line in range(12):
        canvas.setFont(rng.choice(FONTS), rng.uniform(5, 7))
        canvas.drawString(50, 60 + 9 * line, words(rng, 6))


def crowded(canvas, rng):
    size = rng.uniform(7, 10)
    canvas.setFont(rng.choice(FONTS), size)
    for line in range(14):
        canvas.drawString(50, 50 + size * rng.uniform(0.85, 0.95) * line, words(rng, 6))


def overlapping(canvas, rng):
    for line in range(4):
        text = words(rng, 4)
        shift = rng.uniform(0.2, 0.6)  # drawn twice to look bold
        canvas.drawString(60, 60 + 30 * line, text)
        canvas.drawString(60 + shift, 60 + 30 * line, text)
        canvas.drawString(60 + rng.uniform(0, 20), 66 + 30 * line, words(rng, 3))


def scaled_font(canvas, rng):
    scale = rng.uniform(6, 14)
    canvas.scale(scale, scale)
    canvas.setFont(rng.choice(FONTS), 1)
    canvas.drawString(50 / scale, 100 / scale, words(rng, 4))


def slanted(canvas, rng):
    canvas.translate(200, 110)
    canvas.rotate(rng.uniform(-30, 30))
    canvas.drawCentredString(0, 0, words(rng, 3))


HIDDEN = [
    white_text,
    invisible_mode,
    transparent,
    matching_background,
    covered_by_box,
    covered_by_picture,
    off_the_page,
    clipped_away,
    tiny,
    white_across_visible,
    white_in_pieces,
]
NORMAL = [
    plain,
    coloured,
    letter_by_letter,
    small_print,
    crowded,
    overlapping,
    scaled_font,
    slanted,
]


def picture(rng):
    return ImageReader(Image.frombytes("RGB", (16, 4), rng.randbytes(16 * 4 * 3)))


def random_pdf(kind, seed, rotated=False, cropped=False):
    """Return the PDF and the hidden text in it, if any."""
    rng = random.Random(f"{kind.__name__} {seed}")
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=PAGE)
    body(canvas, rng)
    canvas.setFont(rng.choice(FONTS), rng.uniform(8, 12))
    secret = kind(canvas, rng)
    canvas.save()
    if not (rotated or cropped):
        return buffer.getvalue(), secret

    page = PdfReader(buffer).pages[0]
    if rotated:
        page.rotate(rng.choice([90, 180, 270]))
    if cropped:
        page.cropbox = RectangleObject(CROP)
    writer = PdfWriter()
    writer.add_page(page)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue(), secret
