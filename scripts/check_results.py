"""Validate saved experiment tables and optionally a complete bench_hybrid run."""
import argparse
import csv
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SIZES = dict(large=5000, adapt=1500, scans=5, extra=10, body=10)
VERSIONS = dict(paddle="V1", adapt="V2", v3="V3")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def metrics(row, size, label):
    require(type(row["lines"]) is int and row["lines"] == size, label + ": lines")
    require(type(row["exact"]) is int and 0 <= row["exact"] <= size, label + ": exact")
    for key in ("CER", "WER"):
        val = row[key]
        # Insertions can legitimately raise an error rate above one.
        require(type(val) in (float, int) and math.isfinite(val) and val >= 0, label + ": " + key)


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check_tables():
    weights, pairs = {}, set()
    for row in read_csv("docs/practice/v3.csv"):
        key, split = VERSIONS[row["model"]], row["split"]
        require((key, split) not in pairs, "duplicate OCR result")
        pairs.add((key, split))
        sha = row["sha256"]
        require(digest(sha) and weights.setdefault(key, sha) == sha, key + ": weights")
        metrics({k: cast(row[k]) for k, cast in dict(lines=int, exact=int, CER=float, WER=float).items()},
                SIZES[split], key + "/" + split)
    require(len(pairs) == len(VERSIONS) * len(SIZES), "missing OCR results")
    rows = read_csv("docs/coursework/edges.csv")
    require(sorted(r["kind"] for r in rows) ==
            sorted(["add_first", "add_last", "drop_first", "drop_last", "total"]), "edges: cases")
    total = next(r for r in rows if r["kind"] == "total")
    for r in rows:
        n, protected, one, three, missed = (int(r[k]) for k in
            ("trials", "protected_exact", "top1", "top3", "other_misses"))
        require(n == (400 if r is total else 100) and 0 <= one <= three <= n
                and min(protected, missed) >= 0 and three + protected + missed == n, r["kind"])
    for k in total.keys() - {"kind"}:
        require(int(total[k]) == sum(int(r[k]) for r in rows if r is not total), "edges: " + k)
    lengths = read_csv("docs/coursework/edges_by_length.csv")
    require([r["letters"] for r in lengths] == ["5", "6", "7", "8", "9", ""], "edges: lengths")
    for k in ("trials", "protected_exact", "top1", "top3"):
        require(sum(int(r[k]) for r in lengths[:-1]) == int(lengths[-1][k]) == int(total[k]),
                "edges by length: " + k)
    return weights


def check_run(data, weights):
    require(set(data) == {"large", "adapt"}, "Expected both large and adapt. Check that the run finished.")
    models = set(weights) | {"Базовая"}
    for split, result in data.items():
        n = SIZES[split]
        require(result["size"] == n and result["seed"] == 61 and digest(result["manifest_sha256"]), split)
        require(type(result["review"]) is int and 0 <= result["review"] <= n, split + ": review")
        hashes = result["weights"]
        require(set(hashes) == models and digest(hashes["Базовая"])
                and all(hashes[k] == v for k, v in weights.items())
                and hashes == data["large"]["weights"], split + ": unexpected weights")
        require(set(result["metrics"]) == models | {"hybrid"}, split + ": incomplete comparison")
        for model, row in result["metrics"].items():
            metrics(row, n, split + "/" + model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", type=Path)
    path = parser.parse_args().run
    versions = check_tables()
    print("OK: 15 OCR rows and 400 dictionary trials (aggregates)")
    if path:
        results = json.loads(path.read_text(encoding="utf-8-sig"))
        check_run(results, versions)
        for name, result in results.items():
            m = result["metrics"]
            delta = m["hybrid"]["exact"] - m["V3"]["exact"]
            print(f"{name}: hybrid minus V3 = {delta:+d} exact, review {result['review']}/{result['size']}")
