"""Noncommercial evaluation on book scans; never re-publish images."""

import argparse
import io
import json
import urllib.request
import urllib.error
from pathlib import Path

from PIL import Image

from backend.ocr.document import process, above_footnotes
from experiments.evaluate import score
from backend.database.search import normalize

ROOT = Path("data/book_eval")
URL = "https://datasets-server.huggingface.co/first-rows?dataset=freococo%2Focr_arabic_books&config=al_ghayah&split=train"


def cached(path, url):
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            path.write_bytes(response.read())
    return path.read_bytes()


def page(idx):
    meta = ROOT / "metadata.json"
    target = ROOT / f"{idx}.jpg"
    for attempt in range(2):
        row = json.loads(cached(meta, URL))["rows"][idx]["row"]
        if row["file_name"] != f"images/{40003 + idx}.jpg":
            raise ValueError("Book page order changed")
        try:
            return row, cached(target, row["image"]["src"])
        except urllib.error.HTTPError as error:
            if attempt or error.code not in (401, 403):
                raise
            # The signed URL in cached metadata may have expired.
            with urllib.request.urlopen(URL, timeout=60) as response:
                fresh = response.read()
            json.loads(fresh)
            meta.write_bytes(fresh)


def plain(text):
    return " ".join(normalize(text).split())


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--extra", action="store_true", help="Use pages 40013–40022")
    parser.add_argument("--body-only",action="store_true")
    args = parser.parse_args()
    modes = ("auto", "auto-trained", "block") if args.compare else ("auto", "block")
    for mode in modes:
        pairs = []
        for i in range(10, 20) if args.extra else range(3, 8):
            row, raw = page(i)
            with Image.open(io.BytesIO(raw)) as im:
                page_image, cropped = above_footnotes(im) if args.body_only else (im,False)
                result = process(page_image, mode, False)
            pairs.append((plain(row["body"]), plain(result["text"])))
            print(
                json.dumps(
                    dict(
                        mode=mode,
                        page=row["file_name"],
                        engine=result["engine"],
                        cropped=cropped,
                        **score(pairs[-1:]),
                    )
                ),
                flush=True,
            )
        print(json.dumps(dict(mode=mode, page="total", **score(pairs))), flush=True)
