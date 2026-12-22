import hashlib
import secrets

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend import api, security


def test_limits(monkeypatch):
    limits = security.Attempts()
    monkeypatch.setattr(security, "monotonic", lambda: 10)
    for i in range(5):
        limits.reserve(str(i), "blocked")
    with pytest.raises(HTTPException) as exc:
        limits.reserve("other", "blocked")
    assert exc.value.status_code == 429
    for i in range(30):
        limits.reserve("one", str(i))
    with pytest.raises(HTTPException):
        limits.reserve("one", "more")
    monkeypatch.setattr(security, "monotonic", lambda: 71)
    limits.reserve("one", "blocked")


def test_policy_and_redaction():
    with TestClient(api.app) as client:
        for value in ("a" * 25, "abcdefghijklmnopqrstuvwxyz", "1q2w3e4r5t6y7u8i", "123456789012345", secrets.token_hex(6), "qwerty123456789", "x" * 140):
            response = client.post("/account/register", json={
                "login": secrets.token_hex(7), "password": value})
            assert response.status_code == 422 and value not in response.text


@pytest.mark.parametrize("size", [5, 14])
def test_old_account(size):
    login = secrets.token_hex(6)
    old = secrets.token_hex(size)
    salt = secrets.token_hex(16)
    legacy = salt + ":" + hashlib.scrypt(
        old.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    with TestClient(api.app) as client:
        with api.connect() as db:
            uid = db.execute(api.sql("register"), (login, legacy)).fetchone()[0]
            db.execute(api.sql("save_translation"), (uid, "كتاب", "книга", False))
        data = dict(login=login, password=old)
        result = client.post("/account/login", json=data)
        if size == 5:
            assert result.status_code == 403
            assert client.get("/me").status_code == 401
            data["new_password"] = secrets.token_hex(15)
            result = client.post("/account/login", json=data)
        assert result.status_code == 200
        assert client.get("/history").json() == [["كتاب", "книга"]]
        previous = client.cookies["sid"]
        current = data.get("new_password", old)
        with api.connect() as db:
            saved = db.execute(api.sql("login"), (login,)).fetchone()[1]
            assert saved.startswith("s2:") and security.verify(current, saved)
        new = secrets.token_hex(18)
        assert client.post("/account/login", json=dict(
            login=login, password=current, new_password=new)).is_success
        with api.connect() as db:
            assert not db.execute(api.sql("session_owner"), (api.digest(previous),)).fetchone()
        assert client.post("/account/login", json=dict(login=login, password=current)).status_code == 401
        assert client.post("/account/login", json=dict(login=login, password=new)).status_code == 200
