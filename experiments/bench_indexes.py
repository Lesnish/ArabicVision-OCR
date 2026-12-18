"""Measure identical filters on isolated temp tables. Run after application startup."""

import json
import random
import statistics

from psycopg import sql

from backend.database.connection import connect
from backend.database.search import lookup


def run(db):
    db.execute("SET LOCAL pg_trgm.similarity_threshold = 0.30")
    words = [
        r[0]
        for r in db.execute(
            'SELECT word FROM dictionary WHERE frequency>0 AND length(word) BETWEEN 5 AND 9 ORDER BY word COLLATE "C"'
        )
    ]
    rng = random.Random(61)
    samples = rng.sample(words, 200)
    stats = {}
    for mode in ("deletion", "substitution", "insertion", "transposition"):
        ranks = []
        for w in samples:
            i = rng.randrange(1, len(w) - 1)
            letter = rng.choice([x for x in "بتثجحخدذرزسشصضطظعغفقكلمنهوي" if x != w[i]])
            if mode == "transposition":
                valid = [j for j in range(len(w) - 1) if w[j] != w[j + 1]]
                if not valid:
                    continue
                i = rng.choice(valid)
            q = {
                "deletion": w[:i] + w[i + 1 :],
                "substitution": w[:i] + letter + w[i + 1 :],
                "insertion": w[:i] + letter + w[i:],
                "transposition": w[:i] + w[i + 1] + w[i] + w[i + 2 :],
            }[mode]
            pred = [r["word"] for r in lookup(db, q) if " " not in r["word"]][:3]
            ranks.append(pred.index(w) + 1 if w in pred else 0)
        stats[mode] = dict(
            n=len(ranks), top1=ranks.count(1), top3=sum(1 <= x <= 3 for x in ranks)
        )
    plans = {}
    times = {}
    sizes = {}
    variants = ["plain", "gist", "gin"]
    for kind in variants:
        db.execute(
            sql.SQL(
                'CREATE TEMP TABLE {} ON COMMIT DROP AS SELECT word FROM dictionary ORDER BY word COLLATE "C"'
            ).format(sql.Identifier(kind))
        )
        if kind != "plain":
            db.execute(
                sql.SQL("CREATE INDEX {} ON {} USING {} (word {})").format(
                    *map(
                        sql.Identifier, [kind + "_idx", kind, kind, kind + "_trgm_ops"]
                    )
                )
            )
            sizes[kind] = db.execute(
                "SELECT pg_relation_size(%s::regclass)", (kind + "_idx",)
            ).fetchone()[0]
        db.execute(sql.SQL("ANALYZE {}").format(sql.Identifier(kind)))
        times[kind] = []
    for w in samples[:30]:
        q = w[:2] + w[3:]
        expected = None
        rng.shuffle(variants)
        for kind in variants:
            statement = sql.SQL(
                'SELECT word FROM {} WHERE word %% %s ORDER BY similarity(word,%s) DESC, word COLLATE "C" LIMIT 3'
            ).format(sql.Identifier(kind))
            result = db.execute(statement, (q, q)).fetchall()
            if expected is not None:
                assert expected == result
            expected = result
            for _ in range(3):
                p = db.execute(
                    sql.SQL("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ") + statement,
                    (q, q),
                ).fetchone()[0][0]
                times[kind].append(p["Execution Time"])
                plans.setdefault(kind, dict(query=q, plan=p))
    return dict(
        version=db.info.server_version,
        words=db.execute("SELECT entries FROM av_dictionary_stats").fetchone()[0],
        accuracy=stats,
        index_bytes=sizes,
        median_ms={k: round(statistics.median(v), 4) for k, v in times.items()},
        samples_ms=times,
        example=plans,
    )


if __name__ == "__main__":
    with connect() as db:
        print(json.dumps(run(db), indent=2, ensure_ascii=False))
