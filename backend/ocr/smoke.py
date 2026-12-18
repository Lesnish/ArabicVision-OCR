"""Check OCR exports on a fixed page without changing model files."""

from PIL import Image

from backend.paths import EXPORTS, ROOT
from backend.ocr.document import REC, available, process


def main():
    models = dict(available())
    if REC not in models.values():
        raise RuntimeError("Missing or incomplete base model")
    for name, folder in EXPORTS.items():
        if name not in models:
            if folder.exists():
                raise RuntimeError(f"Incomplete export for {name} in {folder}")
            print(f"{name} skipped (not installed)")
    with Image.open(ROOT / "examples/page.png") as page:
        for name, path in models.items():
            result = process(page, "auto", False, recognizer=path)
            count = len(result["lines"])
            print(result["engine"], count, "lines", flush=True)
            if count != 5 or not result["engine"].startswith("PaddleOCR"):
                raise RuntimeError(f"{name} failed the five-line OCR check")


if __name__ == "__main__":
    main()
