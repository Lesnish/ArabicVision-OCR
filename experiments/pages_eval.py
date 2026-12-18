from pathlib import Path

from PIL import Image

from backend.ocr.document import process
from experiments.evaluate import score


def page(rows):
    images = [Image.open(Path("data") / path).convert("RGB") for path, _ in rows]
    im = Image.new(
        "RGB",
        (max(i.width for i in images) + 40, sum(i.height + 12 for i in images) + 28),
        "white",
    )
    y = 12
    for i in images:
        im.paste(i, (im.width - i.width - 20, y))
        y += i.height + 12
    return im


if __name__ == "__main__":
    rows = [
        x.split("\t")
        for x in Path("data/test.txt").read_text(encoding="utf8").splitlines()
    ]
    pairs = []
    for i in range(0, 100, 5):
        group = rows[i : i + 5]
        im = page(group)
        if not i:
            Path("examples").mkdir(exist_ok=True)
            im.save("examples/page.png")
        res = process(im, "auto", False)
        pairs.append(("\n".join(label for _, label in group), res["text"]))
        print(i, len(res["lines"]), flush=True)
    print(pairs[0], score(pairs))
