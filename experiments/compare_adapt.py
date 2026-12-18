"""Evaluate exported models without replacing active weights."""

import argparse
import hashlib
import io
import json
from pathlib import Path

from PIL import Image

from backend.ocr import document
from experiments.evaluate import score
from experiments.paddle_eval import evaluate
from experiments.scans_eval import ROOT, page, plain


def compare(names, splits, output):
    models = {name: Path("artifacts", name, "export") for name in names}
    for model in models.values():
        for ext in ("json", "pdiparams", "yml"):
            path = model / f"inference.{ext}"
            if not path.is_file() or not path.stat().st_size:
                raise SystemExit(f"Missing export: {path}")
    for split in splits:
        if (
            split in ("large", "adapt")
            and not Path("data", split, "test.txt").is_file()
        ):
            raise SystemExit(f"Missing data/{split}/test.txt")
    ROOT.mkdir(parents=True, exist_ok=True)
    records = []
    for split in splits:
        for name, model in models.items():
            digest = hashlib.sha256(
                (model / "inference.pdiparams").read_bytes()
            ).hexdigest()
            print(name, split, digest, flush=True)
            engines = []
            if split in ("large", "adapt"):
                metrics = evaluate(model, Path("data", split))
            else:
                pairs = []
                for idx in range(3, 8) if split == "scans" else range(10, 20):
                    row, data = page(idx)
                    with Image.open(io.BytesIO(data)) as im:
                        if split == "body":
                            im, _ = document.above_footnotes(im)
                        result = document.process(im, "auto", False, recognizer=model)
                    engines.append(result["engine"])
                    print(name, row["file_name"], result["engine"], flush=True)
                    pairs.append((plain(row["body"]), plain(result["text"])))
                metrics = score(pairs)
            print(json.dumps(metrics), flush=True)
            records.append(
                {
                    "model": name,
                    "sha256": digest,
                    "split": split,
                    "engines": engines,
                    **metrics,
                }
            )
            tmp = output.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(records, indent=2, ensure_ascii=False), encoding="utf8"
            )
            tmp.replace(output)
    print("Saved", output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--models",
        nargs="+",
        choices=["paddle", "adapt", "v3"],
        default=["paddle", "adapt"],
    )
    parser.add_argument(
        "--splits",
        nargs="+",
        choices=["large", "adapt", "scans", "extra", "body"],
        default=["adapt", "large", "scans", "extra", "body"],
    )
    args = parser.parse_args()
    from datetime import datetime

    out = Path("artifacts") / datetime.now().strftime(
        "comparison-%Y%m%d-%H%M%S-%f.json"
    )
    compare(args.models, args.splits, out)
