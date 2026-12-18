"""Rank whole OCR lines. Never silently insert a spelling correction."""

from collections import Counter
from backend.database.search import normalize, TOKEN


def words(text):
    return [normalize(w) for w in TOKEN.findall(text) if len(normalize(w)) > 1]


def select_lines(result, db):
    tokens = sorted(
        {
            w
            for row in result["lines"]
            for item in row.get("choices", [])
            for w in words(item["text"])
        }
    )
    known = (
        {
            row[0]
            for row in db.execute(
                "SELECT word FROM dictionary WHERE word = ANY(%s::text[])", (tokens,)
            )
        }
        if tokens
        else set()
    )
    for row in result["lines"]:
        candidates = row.get("choices", [])
        if not candidates:
            continue
        votes = Counter(c["text"] for c in candidates)
        for c in candidates:
            terms = words(c["text"])
            coverage = sum(t in known for t in terms) / len(terms) if terms else 0
            c["score"] = round(
                0.55 * c["confidence"]
                + 0.30 * votes[c["text"]] / len(candidates)
                + 0.15 * coverage,
                5,
            )
        best = max(candidates, key=lambda c: c["score"])
        row.update(
            text=best["text"],
            source=best["source"],
            review=len(votes) > 1 or best["confidence"] < 0.8,
        )
    result["text"] = "\n".join(row["text"] for row in result["lines"])
    return result
