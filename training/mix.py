"""Build V3 manifests without copying images or reusing held-out labels."""

from pathlib import Path
import random

from PIL import Image

from training.generate import generate


def build_mix(
    root, fonts, extra=18000, sizes=((40000, 5000, 5000), (12000, 1500, 1500))
):
    folder = root / "v3"
    folder.mkdir(exist_ok=True, parents=True)
    seen = set()
    train = []
    val = []
    rng = random.Random(613)
    for source, counts in zip(("large", "adapt"), sizes):
        for split, n in zip(("train", "val", "test"), counts):
            rows = (
                (root / source / f"{split}.txt").read_text(encoding="utf8").splitlines()
            )
            if len(rows) != n:
                raise ValueError(f"{source}/{split}: expected {n}, found {len(rows)}")
            for row in rows:
                image, label = row.split("\t")
                if (
                    label in seen
                    or not label.strip()
                    or Path(image).parent != Path(split)
                ):
                    raise ValueError(f"Duplicate or invalid row: {row}")
                seen.add(label)
            if split == "train":
                train.extend(source + "/" + row for row in rows)
            elif split == "val":
                val.extend(
                    source + "/" + row
                    for row in rng.sample(rows, min(s[1] for s in sizes))
                )
    new = folder / "extra"
    if not (new / "ready").exists():
        print(f"Generating {extra} fresh training lines", flush=True)
        generate(new, extra, fonts, varied=True, exclude=seen)
        (new / "ready").write_text(str(extra))
    lines = (new / "train.txt").read_text(encoding="utf8").splitlines()
    if len(lines) != extra:
        raise ValueError("Incomplete V3 data")
    for row in lines:
        image, label = row.split("\t")
        if label in seen or Path(image).parent != Path("train"):
            raise ValueError(row)
        seen.add(label)
        train.append("v3/extra/" + row)
    for split, rows in [("train", train), ("val", val)]:
        for i, row in enumerate(rows, 1):
            with Image.open(root / row.split("\t")[0]) as im:
                im.load()
            if i % 1000 == 0 or i == len(rows):
                print(f"Checked {split} {i}/{len(rows)}", flush=True)
        rng.shuffle(rows)
        (folder / f"{split}.txt").write_text("\n".join(rows) + "\n", encoding="utf8")
    return folder
