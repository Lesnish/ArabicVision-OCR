"""Private, optional inference services. No host ports in split mode."""

import io
import os
import subprocess
import time

import httpx
from fastapi import FastAPI, HTTPException, Request
from PIL import Image

from backend.paths import ROOT, complete_export
from backend.translation.nllb import translate, translate_details

ocr_service = FastAPI()
translation_service = FastAPI()


def remote(url, **kwargs):
    try:
        response = httpx.post(url, trust_env=False, timeout=600, **kwargs)
        if response.is_error:
            raise HTTPException(
                response.status_code, response.json().get("detail", "Ошибка обработки")
            )
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "Сервис обработки не отвечает") from exc


def scan(raw, mode, clean, body_only=False):
    if mode not in (
        "auto",
        "line",
        "block",
        "auto-trained",
        "line-trained",
        "auto-adapt",
        "line-adapt",
        "auto-hybrid",
        "line-hybrid",
        "auto-v3",
        "line-v3",
    ):
        raise HTTPException(400, "Неизвестный режим")
    if len(raw) > 8000000:
        raise HTTPException(413, "Максимум 8 МБ")
    if os.getenv("OCR_URL"):
        return remote(
            os.environ["OCR_URL"],
            content=raw,
            params={"mode": mode, "clean": clean, "body_only": body_only},
        )
    from backend.ocr.document import V3, TRAINED, ADAPTED, process, above_footnotes

    folder = (
        V3 if mode.endswith("-v3") else ADAPTED if mode.endswith("-adapt") else TRAINED
    )
    if mode.endswith(("-trained", "-adapt", "-v3")) and not complete_export(folder):
        raise HTTPException(
            503, f"Добавьте модель в {folder.relative_to(ROOT)} или выберите базовую модель"
        )

    start = time.perf_counter()
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.width * im.height > 16000000:
                raise HTTPException(413, "Максимум 16 Мп")
            if body_only and not mode.startswith("line"):
                page, cropped = above_footnotes(im)
                result = process(page, mode, clean)
                if cropped and result.get("height"):
                    result["height"] = (
                        im.width if im.getexif().get(274) in (5, 6, 7, 8) else im.height
                    )
                result["cropped"] = cropped
                result["engine"] += (
                    " · без сносок" if cropped else " · разделитель не найден"
                )
            else:
                result = process(im, mode, clean)
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        raise HTTPException(503, "Проверьте установку OCR и файлы моделей") from exc
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(
            400, "Проверьте файл или выберите фрагмент страницы"
        ) from exc
    if not result["text"]:
        raise HTTPException(422, "Текст не найден")
    result["ms"] = round((time.perf_counter() - start) * 1000)
    return result


@ocr_service.post("/read")
async def recognize(request: Request, mode: str, clean: bool, body_only: bool = False):
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(scan, await request.body(), mode, clean, body_only)


@translation_service.post("/run")
def run(body: dict):
    try:
        if body.get("variants"):
            return translate_details(body["text"])
        return {"result": translate(body["text"])}
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except (OSError, ImportError) as exc:
        raise HTTPException(503, "Модель перевода недоступна") from exc
