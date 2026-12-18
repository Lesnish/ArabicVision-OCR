"""One reproducible deletion per word. Test database only."""

import json
import random
import statistics
import time
from pathlib import Path

from backend.database.connection import connect
from backend.database.search import lookup, populate

with connect() as db:
    db.execute(Path("schema.sql").read_text(encoding="utf8"))
    populate(db)
    words = [
        r[0]
        for r in db.execute(
            'SELECT word FROM dictionary WHERE frequency>0 ORDER BY word COLLATE "C"'
        ).fetchall()
    ]
    rng = random.Random(61)
    pairs = []
    for w in rng.sample([w for w in words if 5 <= len(w) <= 9], 200):
        i = rng.randrange(1, len(w) - 1)
        pairs.append((w[:i] + w[i + 1 :], w))
    print(lookup(db, "كتتب"), flush=True)
    for mode in ("exact", "trigram", "combined"):
        hits = []
        timings = []
        for q, w in pairs:
            start = time.perf_counter()
            if mode == "combined":
                pred = [x["word"] for x in lookup(db, q)]
            elif mode == "exact":
                pred = [
                    r[0]
                    for r in db.execute(
                        "SELECT word FROM dictionary WHERE word=%s", (q,)
                    )
                ]
            else:
                pred = [
                    r[0]
                    for r in db.execute(
                        "SELECT word FROM dictionary ORDER BY word <-> %s LIMIT 3", (q,)
                    )
                ]
            hits.append(pred.index(w) + 1 if w in pred else 0)
            timings.append((time.perf_counter() - start) * 1000)
        print(
            json.dumps(
                dict(
                    mode=mode,
                    total=len(words),
                    cases=len(hits),
                    top1=hits.count(1),
                    top3=sum(bool(h) for h in hits),
                    median_ms=round(statistics.median(timings), 3),
                )
            ),
            flush=True,
        )
