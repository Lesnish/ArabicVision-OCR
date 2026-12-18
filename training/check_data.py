"""Validate all images, labels and split isolation before training."""

import sys, json
from pathlib import Path
from PIL import Image


def audit(root):
    seen = set()
    report = {}
    for section in ["train", "val", "test"]:
        count = 0
        for line in (root / (section + ".txt")).read_text(encoding="utf8").splitlines():
            path, text = line.split("\t")
            if not text.strip() or text in seen or not path.startswith(section + "/"):
                raise ValueError(path)
            seen.add(text)
            with Image.open(root / path) as image:
                image.load()
            count += 1
            if count % 1000 == 0:
                print(section, count, flush=True)
        if not count:
            raise ValueError(section)
        report[section] = count
    print(json.dumps(report))


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
