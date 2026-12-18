"""Single-column Arabic page OCR. Coordinates refer to EXIF-corrected input."""

from functools import lru_cache
from threading import Lock

import cv2
import numpy as np
from PIL import ImageOps

from backend.paths import MODELS, EXPORTS, complete_export
from backend.ocr.paddle import recognize, scored
from backend.ocr.vision import read

lock = Lock()
V3 = EXPORTS["V3"]
ADAPTED = EXPORTS["V2"]
TRAINED = EXPORTS["V1"]
REC = MODELS / "arabic_PP-OCRv5_mobile_rec_infer"


@lru_cache(maxsize=1)
def detector():
    from paddle import inference

    stem = str(MODELS / "PP-OCRv5_mobile_det_infer/inference.")
    cfg = inference.Config(stem + "json", stem + "pdiparams")
    cfg.disable_gpu()
    cfg.disable_glog_info()
    cfg.disable_mkldnn()
    cfg.set_cpu_math_library_num_threads(2)
    return inference.create_predictor(cfg)


def boxes(image):
    h, w = image.shape[:2]
    scale = 960 / max(w, h)
    W, H = [max(32, round(d * scale / 32) * 32) for d in (w, h)]
    x = cv2.resize(image, (W, H)).astype("float32") / 255
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    with lock:
        model = detector()
        model.get_input_handle(model.get_input_names()[0]).copy_from_cpu(
            np.ascontiguousarray(x.transpose(2, 0, 1)[None], dtype="float32")
        )
        model.run()
        prob = model.get_output_handle(model.get_output_names()[0]).copy_to_cpu()[0, 0]
    contours, _ = cv2.findContours(
        (prob > 0.3).astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    rects = []
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:1000]:
        x, y, a, b = cv2.boundingRect(contour)
        if min(a, b) < 3 or prob[y : y + b, x : x + a].max() < 0.6:
            continue
        rects.append((x, y, x + a, y + b))
    lines = []
    for l, t, r, d in sorted(rects, key=lambda box: box[1]):
        for row in lines:
            if min(row[3], d) - max(row[1], t) > 0.45 * min(d - t, row[3] - row[1]):
                row[:] = [
                    min(l, row[0]),
                    min(t, row[1]),
                    max(r, row[2]),
                    max(d, row[3]),
                ]
                break
        else:
            lines.append([l, t, r, d])
    if len(lines) > 60:
        raise ValueError("page too dense")
    result = []
    for l, t, r, d in lines:
        p = (d - t) * 0.65
        result.append(
            [
                max(0, int((l - p) * w / W)),
                max(0, int((t - p) * h / H)),
                min(w, int((r + p) * w / W) + 1),
                min(h, int((d + p) * h / H) + 1),
            ]
        )
    return result


def available():
    return [
        (name, path)
        for name, path in [
            ("Базовая", REC),
            ("V1", TRAINED),
            ("V2", ADAPTED),
            ("V3", V3),
        ]
        if complete_export(path)
    ]


def process(im, mode, clean, *, recognizer=None):
    mode, _, variant = mode.partition("-")
    folder = recognizer or {"trained": TRAINED, "adapt": ADAPTED, "v3": V3}.get(
        variant, REC
    )
    if mode == "block":
        return {"text": read(im, clean), "engine": "Tesseract", "lines": []}
    arr = cv2.cvtColor(
        np.asarray(ImageOps.exif_transpose(im).convert("RGB")), cv2.COLOR_RGB2BGR
    )
    h, w = arr.shape[:2]
    regions = boxes(arr) if mode == "auto" else [[0, 0, w, h]]
    if clean:
        gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
        arr = cv2.cvtColor(
            cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1],
            cv2.COLOR_GRAY2BGR,
        )
    lines = []
    models = available() if variant == "hybrid" else []
    for l, t, r, d in regions:
        if models:
            choices = []
            for name, path in models:
                text, confidence = scored(path, arr[t:d, l:r])
                if text:
                    choices.append(
                        {"text": text, "confidence": confidence, "source": name}
                    )
            if choices:
                lines.append(
                    {
                        "text": choices[0]["text"],
                        "box": [l, t, r, d],
                        "choices": choices,
                    }
                )
            continue
        value = recognize(folder, arr[t:d, l:r])
        if value:
            lines.append({"text": value, "box": [l, t, r, d]})
    if not lines and mode == "auto":
        return process(im, "block", clean)
    return {
        "text": "\n".join(row["text"] for row in lines),
        "lines": lines,
        "engine": ("Гибрид · " + ", ".join(n for n, _ in models))
        if models
        else {
            V3: "PaddleOCR · V3",
            TRAINED: "PaddleOCR · V1",
            ADAPTED: "PaddleOCR · V2",
        }.get(folder, "PaddleOCR"),
        "width": w,
        "height": h,
    }


def above_footnotes(im):
    """Optional crop for single-column scans with a thin horizontal separator."""
    page = ImageOps.exif_transpose(im)
    gray = np.asarray(page.convert("L"))
    h, w = gray.shape
    kernel = np.ones((1, max(1, w // 5)), np.uint8)
    mask = cv2.morphologyEx((gray < 165).astype("uint8"), cv2.MORPH_OPEN, kernel)
    rules = [
        y
        for x, y, width, height, area in cv2.connectedComponentsWithStats(mask)[2][1:]
        if 0.35 * h < y < 0.93 * h
        and height <= max(2, 0.005 * h)
        and 0.2 * w <= width <= 0.85 * w
    ]
    if len(rules) != 1:
        return page, False
    return page.crop((0, 0, w, int(rules[0]))), True
