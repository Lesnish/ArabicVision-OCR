"""Evaluate the official Paddle inference archive on line crops."""

import sys
from pathlib import Path

import cv2

from backend.ocr.paddle import recognize
from experiments.evaluate import score


def evaluate(folder, root=Path("data")):
    rows = []
    for line in (root / "test.txt").read_text(encoding="utf8").splitlines():
        path, ref = line.split("\t")
        img = cv2.imread(str(root / path))
        rows.append((ref, recognize(folder, img)))
        if len(rows) % 250 == 0:
            print(f"{root}: {len(rows)}", flush=True)
    if not rows:
        raise ValueError(f"Empty test split: {root}")
    return score(rows)


if __name__ == "__main__":
    print(
        evaluate(
            Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data")
        )
    )
