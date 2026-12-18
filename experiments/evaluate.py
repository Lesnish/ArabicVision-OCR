import json
from pathlib import Path

from PIL import Image
from rapidfuzz.distance import Levenshtein as L



def score(rows):
    chars = words = nc = nw = exact = 0
    for ref, hyp in rows:
        chars += L.distance(ref, hyp)
        nc += len(ref)
        words += L.distance(ref.split(), hyp.split())
        nw += len(ref.split())
        exact += ref == hyp
    return dict(lines=len(rows), exact=exact, CER=chars / nc, WER=words / nw)


if __name__ == "__main__":
    from backend.ocr.vision import read

    for clean in (False, True):
        rows = []
        for line in Path("data/test.txt").read_text(encoding="utf8").splitlines():
            path, label = line.split("\t")
            rows.append((label, read(Image.open(Path("data") / path), clean, True)))
        print(json.dumps(dict(otsu=clean, **score(rows))), flush=True)
