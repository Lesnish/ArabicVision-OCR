"""One shared pass per line for all installed exports and their ensemble."""

import argparse
import hashlib
import json
import random
from datetime import datetime
from pathlib import Path
from PIL import Image
from backend.database.connection import connect
from backend.ocr.document import process, available
from experiments.evaluate import score
from backend.ocr.hybrid import select_lines


def measure(db, root, limit):
    manifest = (root / "test.txt").read_bytes()
    samples = manifest.decode("utf-8-sig").splitlines()
    if not samples:
        raise ValueError(f"No test rows in {root}")
    if limit:
        samples = random.Random(61).sample(samples, min(limit, len(samples)))
    models = available()
    if len(models) < 2:
        raise RuntimeError("Need at least two OCR exports")
    rows = {name: [] for name, _ in models}
    rows["hybrid"] = []
    review = 0
    for i, line in enumerate(samples, 1):
        path, ref = line.split("\t")
        if not (root / path).resolve().is_relative_to(root.resolve()) or not ref.strip():
            raise ValueError(f"Invalid test entry in {root}")
        with Image.open(root / path) as im:
            result = process(im, "line-hybrid", False)
        by_model = {}
        if result["lines"]:
            select_lines(result, db)
            first = result["lines"][0]
            review += int(first["review"])
            by_model = {c["source"]: c["text"] for c in first["choices"]}
        for name, _ in models:
            rows[name].append((ref, by_model.get(name, "")))
        rows["hybrid"].append((ref, result["text"] if result["lines"] else ""))
        if i % 50 == 0:
            print(root, i, len(samples), flush=True)
    return {
        "size": len(samples),
        "seed": 61,
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "weights": {k: hashlib.sha256((v / "inference.pdiparams").read_bytes()).hexdigest()
                    for k, v in models},
        "review": review,
        "metrics": {k: score(v) for k, v in rows.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100, help="0 for all rows")
    limit = parser.parse_args().limit
    if limit < 0:
        parser.error("limit must be nonnegative")
    output = Path("artifacts") / datetime.now().strftime("hybrid-%Y%m%d-%H%M%S-%f.json")
    with connect() as db:
        db.autocommit = True
        db.execute("SET default_transaction_read_only = on")
        output.parent.mkdir(exist_ok=True)
        if not db.execute("SELECT EXISTS(SELECT 1 FROM dictionary)").fetchone()[0]:
            raise RuntimeError("Start the application to initialize the dictionary")
        results = {}
        for split in ("large", "adapt"):
            results[split] = measure(db, Path("data", split), limit)
            print(json.dumps(results[split], ensure_ascii=False), flush=True)
            output.write_text(
                json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8"
            )
    print(output)
