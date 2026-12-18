"""Integration check for an isolated PostgreSQL test DB."""

import secrets
from fastapi.testclient import TestClient
from backend import api as app


def test_database_flow():
    original = app.translate
    try:
        app.translate = lambda text: "Книга"
        with TestClient(app.app) as c:
            creds = {
                "login": "demo" + secrets.token_hex(5),
                "password": secrets.token_hex(8),
            }
            assert c.post("/account/register", json=creds).status_code == 200
            assert c.get("/me").json()["words"] >= 30000
            for source, expected in [
                ("كتتب", "كتاب"),
                ("كِتَـاب", "كتاب"),
                ("كتبا", "كتبا"),
                ("مدسرة", "مدرسة"),
            ]:
                rows = c.post("/search", json={"text": source}).json()[source]
                assert expected in [r["word"] for r in rows]
            assert c.post("/translate", json={"text": "كتاب"}).is_success
            c.post("/logout")
            assert c.get("/history").status_code == 401
            assert c.post("/account/login", json=creds).is_success
            assert c.get("/history").json() == [["كتاب", "Книга"]]
    finally:
        app.translate = original


if __name__ == "__main__":
    test_database_flow()
