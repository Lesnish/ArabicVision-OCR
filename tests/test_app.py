import os
import secrets
from pathlib import Path

from fastapi.testclient import TestClient

from backend import api as app
from experiments.evaluate import score
from backend.database.search import normalize


def test_metrics():
    assert normalize("كِتَـاب") == "كتاب"
    assert score([("كتاب", "كتتب")])["CER"] == 0.25


def test_workflow(monkeypatch):
    if not os.getenv("LIVE_TRANSLATION"):
        monkeypatch.setattr(app, "translate", lambda text: "Книга")
    with TestClient(app.app) as c:

        def signup():
            a = dict(login="test" + secrets.token_hex(5), password=secrets.token_hex(8))
            assert c.post("/account/register", json=a).status_code == 200
            return a

        assert c.get("/history").status_code == 401
        a = signup()
        assert c.post("/account/register", json=a).status_code == 409
        assert c.post("/ocr", files={"file": ("x.jpg", b"bad")}).status_code == 400
        image = Path("examples/900.jpg")
        assert c.post(
            "/ocr?mode=line", files={"file": (image.name, image.read_bytes())}
        ).json()["text"]
        item = c.post("/search", json={"text": "كتتب،"}).json()["كتتب"]
        assert any(x["word"] == "كتاب" and x["edits"] == 1 for x in item)
        result = c.post("/translate", json={"text": "كتاب"}).json()
        print(result)
        assert result["result"]
        c.post("/logout")
        assert c.get("/history").status_code == 401
        signup()
        assert c.get("/history").json() == []
        c.post("/account/login", json=a)
        assert c.get("/history").json() == [["كتاب", result["result"]]]


def test_pages_and_account_isolation():
    with TestClient(app.app) as c:
        name = "u" + secrets.token_hex(6)
        assert c.post(
            "/account/register", json={"login": name, "password": secrets.token_hex(9)}
        ).is_success
        assert c.get("/me").json()["words"] >= 30000
        assert c.get("/ui.js").is_success
        page = c.get("/page.png").content
        bad = c.post("/ocr?mode=bad", files={"file": ("page.png", page)})
        assert bad.status_code == 400
        scan = c.post("/ocr?mode=auto", files={"file": ("page.png", page)}).json()
        assert scan["engine"] == "PaddleOCR"
        assert len(scan["lines"]) == 5
        assert scan["lines"][0]["text"] == "سمع يوسف العنوان اليوم"
        exact = c.post("/search", json={"text": "كِتَـاب"}).json()
        assert exact["كِتَـاب"][0]["edits"] == 0
        assert c.post("/translate", json={"text": "   "}).status_code == 422
        c.post("/logout")
        assert c.post("/search", json={"text": "كتاب"}).status_code == 401


def test_long_text():
    from types import SimpleNamespace

    from backend.translation.nllb import chunks

    def encode(text):
        return SimpleNamespace(input_ids=text.split())

    assert list(chunks("مرحبا\nكتاب", encode)) == ["مرحبا", "كتاب"]
    assert [len(x.split()) for x in chunks("كتاب " * 260, encode)] == [256, 4]
