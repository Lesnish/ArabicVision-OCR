import secrets
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import api as app


def test_history_pagination_ownership_and_memory(monkeypatch):
    monkeypatch.delenv("TRANSLATION_URL", raising=False)
    with TestClient(app.app) as c:
        def signup():
            creds = dict(login=secrets.token_hex(7), password=secrets.token_hex(10))
            assert c.post("/account/register", json=creds).is_success
            return creds

        def translate(paragraph=False):
            with patch("backend.api.translate_details", return_value=dict(result="Работа", segments=[])):
                return c.post("/translate?variants=true&paragraph="+str(paragraph),
                              json={"text": "عمل"}).json()

        assert c.get("/history/page").status_code == 401
        first = signup()
        entry = translate()["id"]
        url = f"/history/{entry}"
        assert c.post(url+"/revision", json={"result": "Труд"}).is_success
        assert translate()["previous"] == "Труд"
        assert "previous" not in translate(True)
        assert c.post(url+"/favorite", json={"favorite": True}).is_success
        with app.connect() as db:
            db.execute("INSERT INTO history(uid,source,result) SELECT uid, 'نص', 'Текст' "
                       "FROM history CROSS JOIN generate_series(1,21) WHERE id=%s", (entry,))
        page = c.get("/history/page").json()
        assert len(page["items"]) == 20
        page2 = c.get("/history/page", params={"before": page["next"]}).json()
        assert len(page2["items"]) == 4 and page2["next"] is None
        assert c.get("/history/page?favorites=true").json()["items"][0]["id"] == entry
        assert c.get("/history/page", params={"q":"ТРУД"}).json()["items"][0]["favorite"]
        c.post("/logout")
        signup()
        assert "previous" not in translate()
        assert c.post(url+"/favorite", json={"favorite": False}).status_code == 404
        assert c.delete(url).status_code == 404
        c.post("/logout")
        c.post("/account/login", json=first)
        assert c.delete(url).is_success
        assert c.delete(url).status_code == 404
        assert "previous" not in translate()
        assert c.get("/history/page?favorites=true").json()["items"] == []
        assert c.get("/me").json()["definitions"] >= 474


def test_ocr_chart_matches_export():
    import csv
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    data = {}
    with (root / "docs/practice/v3.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows = data.setdefault(r["split"], [])
            assert r["model"] == ["paddle", "adapt", "v3"][len(rows)]
            rows.append([int(r["lines"]), int(r["exact"]), float(r["CER"]), float(r["WER"])])
    chart = (root / "frontend/Analytics.tsx").read_text(encoding="utf-8")
    assert json.dumps(data) in chart
