"""Integration checks with the application schema and real PostgreSQL extensions."""
from fastapi.testclient import TestClient
from backend import api as app


def test_dictionary_contract():
    with TestClient(app.app), app.connect() as db:
        db.execute("SET TRANSACTION READ ONLY")
        def words(q):
            return [r[0] for r in db.execute("SELECT word FROM av_suggest(%s)", (q,))]
        assert words("كتاب") == ["كتاب"]
        assert words("ك") == words("ك"*65) == []
        assert words("مدسرة")[0] == "مدرسة"
        assert db.execute("SELECT word FROM av_split('كتابمدرسة')").fetchone()[0] == "كتاب مدرسة"
        assert db.execute("SELECT word FROM av_split('كتاب')").fetchone() is None
        # The 4–7 character prefilter must retain valid candidates at either edge.
        for token in ("تكتاب", "كتابت", "تتاب", "كتات"):
            matches = words(token)
            assert 0 < len(matches) <= 3
            if matches != [token]:
                assert "كتاب" in matches


def test_edge_snapshot():
    """Catch stale dashboard numbers when the fixed benchmark changes."""
    import csv
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    with (root / "docs/coursework/edges.csv").open(encoding="utf-8") as src:
        expected = [(kind, *map(int, counts)) for kind, *counts in list(csv.reader(src))[1:]]
    with TestClient(app.app), app.connect() as db:
        db.autocommit = True
        cur = db.execute((root / "bench_edges.sql").read_text(encoding="utf-8"))
        results = []
        while True:
            if cur.description:
                results.extend(cur.fetchall())
            if not cur.nextset():
                break
    assert results == expected
    ui = (root / "frontend/Analytics.tsx").read_text(encoding="utf-8")
    for _, n, protected, first, top, _ in results:
        assert f"n: {n}, exact: {protected}, first: {first}, top: {top} " in ui
