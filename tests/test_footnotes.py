from PIL import Image, ImageDraw

from backend.ocr.document import above_footnotes


def test_separator():
    page = Image.new("L", (800, 1000), 255)
    draw = ImageDraw.Draw(page)
    draw.line((400, 650, 750, 650), fill=0, width=2)
    result, cropped = above_footnotes(page)
    assert cropped and result.size == (800, 650)
    assert page.size == (800, 1000)
    draw.line((400, 780, 750, 780), fill=0, width=2)
    assert not above_footnotes(page)[1]


def test_short_line_and_header():
    page = Image.new("L", (800, 1000), 255)
    draw = ImageDraw.Draw(page)
    draw.line((400, 100, 750, 100), fill=0, width=2)
    draw.line((400, 700, 460, 700), fill=0, width=2)
    assert not above_footnotes(page)[1]
