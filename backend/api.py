import hashlib
import os
import secrets
from contextlib import asynccontextmanager

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from backend.security import attempts, encode, validate, verify, weak
from pydantic import BaseModel, Field

from backend.paths import ROOT, SCHEMA, EXPORTS, complete_export
from backend.database.connection import connect
from backend.inference import remote, scan
from backend.database.search import populate, suggest
from backend.database.statements import sql
from backend.translation.nllb import translate, translate_details, join_paragraphs


@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        db.execute(SCHEMA.read_text(encoding="utf8"))
        db.execute(sql("expire_legacy_sessions"))
        populate(db)
    yield


app = FastAPI(lifespan=lifespan)


class Account(BaseModel):
    login: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,48}$")
    password: str = Field(min_length=8, max_length=128, repr=False)
    new_password: str | None = Field(default=None, max_length=128, repr=False)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/account/"):
        return JSONResponse({"detail": "Проверьте логин и длину пароля."}, status_code=422)
    return await request_validation_exception_handler(request, exc)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def user(sid: str = Cookie("")):
    with connect() as db:
        row = db.execute(sql("session_owner"), (digest(sid),)).fetchone()
    if not row:
        raise HTTPException(401, "Войдите в аккаунт")
    return row[0]


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


@app.post("/account/{action}")
def account(action: str, a: Account, response: Response, request: Request):
    if action not in ("register", "login"):
        raise HTTPException(404)
    login = a.login.lower()
    attempts.reserve(request.client.host if request.client else "local", login)
    with connect() as db:
        if action == "register":
            validate(a.password, login)
            row = db.execute(sql("register"), (login, encode(a.password))).fetchone()
            if not row:
                raise HTTPException(409, "Логин занят")
        else:
            row = db.execute(sql("login"), (login,)).fetchone()
            if not row:
                encode(a.password)
                raise HTTPException(401, "Проверьте логин и пароль")
            if not verify(a.password, row[1]):
                raise HTTPException(401, "Проверьте логин и пароль")
            if a.new_password is not None:
                validate(a.new_password, login)
                if a.password == a.new_password:
                    raise HTTPException(422, "Новый пароль должен отличаться от текущего.")
            elif weak(a.password, login):
                raise HTTPException(403, "Введите новый пароль от 15 символов и повторите вход.")
            if a.new_password is not None or not row[1].startswith("s2:"):
                db.execute(sql("update_password"), (encode(a.new_password or a.password), row[0]))
                db.execute(sql("close_sessions"), (row[0],))
        sid = secrets.token_hex(32)
        db.execute(sql("new_session"), (row[0], digest(sid)))
    attempts.success(login)
    response.set_cookie(
        "sid",
        sid,
        httponly=True,
        samesite="strict",
        max_age=86400,
        secure=os.getenv("HTTPS") == "1",
    )
    return {"login": login}


@app.post("/logout")
def logout(response: Response, sid: str = Cookie("")):
    with connect() as db:
        db.execute(sql("logout"), (digest(sid),))
    response.delete_cookie("sid")
    return {}


@app.get("/me")
def me(uid: int = Depends(user)):
    with connect() as db:
        return dict(
            login=db.execute(sql("username"), (uid,)).fetchone()[0],
            words=db.execute(sql("size")).fetchone()[0],
            definitions=db.execute(sql("gloss_count")).fetchone()[0],
            versions=[name for name, folder in EXPORTS.items() if complete_export(folder)],
        )


@app.get("/ui.css")
def styles():
    return FileResponse(ROOT / "ui.css", media_type="text/css", headers={"Cache-Control": "no-cache"})


@app.get("/ui.js")
def bundle():
    return FileResponse(
        ROOT / "ui.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"}
    )


@app.get("/page.png")
def example():
    return FileResponse(ROOT / "examples/page.png")


@app.post("/ocr")
def ocr(
    file: UploadFile,
    line: bool = False,
    clean: bool = False,
    mode: str = "",
    body_only: bool = False,
    uid: int = Depends(user),
):
    result = scan(
        file.file.read(8000001), mode or ("line" if line else "auto"), clean, body_only
    )

    if mode.endswith("-hybrid") and result["lines"]:
        from backend.ocr.hybrid import select_lines

        with connect() as db:
            select_lines(result, db)
    return result


@app.post("/search")
def search(body: Text, uid: int = Depends(user)):
    with connect() as db:
        return suggest(db, body.text)


@app.post("/translate")
def translation(body: Text, uid: int = Depends(user), paragraph: bool = False,
                variants: bool = False):
    if not body.text.strip():
        raise HTTPException(422, "Введите текст")
    text = join_paragraphs(body.text) if paragraph else body.text
    try:
        if os.getenv("TRANSLATION_URL"):
            details = remote(os.environ["TRANSLATION_URL"], json={"text": text, "variants": variants})
        elif variants:
            details = translate_details(text)
        else:
            details = {"result": translate(text)}
        result = details["result"]
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except (ImportError, OSError):
        raise HTTPException(503, "Модель перевода недоступна")
    with connect() as db:
        if variants:
            prior = db.execute(sql("remembered_translation"), (uid, body.text, paragraph)).fetchone()
            if prior and prior[0] != result:
                details["previous"] = prior[0]
        row = db.execute(sql("save_translation"), (uid, body.text, result, paragraph)).fetchone()
    if variants:
        details["id"] = row[0]
    return details


class Revision(BaseModel):
    result: str = Field(min_length=1, max_length=10000)


@app.post("/history/{entry_id}/revision")
def revision(entry_id: int, body: Revision, uid: int = Depends(user)):
    if not body.result.strip():
        raise HTTPException(422, "Введите перевод")
    with connect() as db:
        if not db.execute(sql("revise_translation"), (body.result, entry_id, uid)).fetchone():
            raise HTTPException(404, "Перевод не найден")
    return {"ok": True}


@app.get("/history")
def history(uid: int = Depends(user)):
    with connect() as db:
        return db.execute(
            sql("history"),
            (uid,),
        ).fetchall()


@app.get("/history/page")
def history_page(q: str = "", favorites: bool = False, before: int | None = None,
                 uid: int = Depends(user)):
    if len(q) > 200 or (before is not None and not 0 < before < 2**63):
        raise HTTPException(422, "Проверьте параметры поиска")
    with connect() as db:
        rows = db.execute(sql("history_page"), (uid, favorites, before, q, q)).fetchall()
    return dict(items=[dict(id=i, source=a, result=b, created=t, favorite=f, paragraph=p)
                       for i, a, b, t, f, p in rows[:20]],
                next=rows[19][0] if len(rows) > 20 else None)


class Bookmark(BaseModel):
    favorite: bool


@app.post("/history/{entry_id}/favorite")
def bookmark(entry_id: int, body: Bookmark, uid: int = Depends(user)):
    with connect() as db:
        if not db.execute(sql("history_star"), (body.favorite, uid, entry_id)).fetchone():
            raise HTTPException(404, "Перевод не найден")
    return {"ok": True}


@app.delete("/history/{entry_id}")
def delete_translation(entry_id: int, uid: int = Depends(user)):
    with connect() as db:
        if not db.execute(sql("history_delete"), (uid, entry_id)).fetchone():
            raise HTTPException(404, "Перевод не найден")
    return {"ok": True}


@app.post("/pdf-page")
def pdf_page(file: UploadFile, page: int = 1, uid: int = Depends(user)):
    import subprocess, sys

    raw = file.file.read(8000001)
    if len(raw) > 8000000:
        raise HTTPException(413, "Максимум 8 МБ")
    if not raw.startswith(b"%PDF-") or page < 1:
        raise HTTPException(400, "Проверьте PDF и номер страницы")
    try:
        data = subprocess.run(
            [sys.executable, str(ROOT / "backend/ocr/pdf_page.py"), str(page)],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=18,
            check=True,
        ).stdout
    except subprocess.SubprocessError as exc:
        raise HTTPException(
            422, "Не удалось открыть страницу. Проверьте номер и защиту PDF."
        ) from exc
    return Response(
        data[4:],
        media_type="image/jpeg",
        headers={
            "X-Page-Count": str(int.from_bytes(data[:4], "big")),
            "Cache-Control": "no-store",
        },
    )


class Export(BaseModel):
    source: str = Field(max_length=2000)
    result: str = Field(max_length=12000)


@app.post("/docx")
def export_translation(body: Export, uid: int = Depends(user)):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.shared import Pt
    import io, re

    doc = Document()
    doc.add_heading("ArabicVision", 0)
    for title, value, rtl in [
        ("Арабский текст", body.source, True),
        ("Перевод", body.result, False),
    ]:
        doc.add_heading(title, 1)
        p = doc.add_paragraph()
        if rtl:
            p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        run = p.add_run(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", value))
        run.font.rtl = rtl
        run.font.size = Pt(16 if rtl else 13)
    buf = io.BytesIO()
    doc.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=ArabicVision.docx"},
    )
