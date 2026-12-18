from io import BytesIO
from unittest.mock import MagicMock, patch
from PIL import Image
from docx import Document
import pytest
from backend.api import (
    pdf_page,
    UploadFile,
    HTTPException,
    Export,
    export_translation,
    translation,
    Text,
)
from backend.ocr.hybrid import select_lines


def test_pdf_and_docx():
    raw = BytesIO()
    im = Image.new("RGB", (150, 80), "white")
    im.save(raw, "PDF", save_all=True, append_images=[im])
    page = pdf_page(UploadFile(BytesIO(raw.getvalue())), 2, 1)
    assert page.headers["x-page-count"] == "2"
    assert Image.open(BytesIO(page.body)).format == "JPEG"
    with pytest.raises(HTTPException):
        pdf_page(UploadFile(BytesIO(raw.getvalue())), 3, 1)
    out = export_translation(Export(source="الكتاب", result="Книга"), 1)
    doc = Document(BytesIO(out.body))
    assert [p.text for p in doc.paragraphs][-3:] == ["الكتاب", "Перевод", "Книга"]


def test_consensus():
    db = MagicMock()
    db.execute.return_value = [("كتاب",)]
    options = [
        dict(text=word, source=str(i), confidence=c)
        for i, (word, c) in enumerate([("كتتب", 0.96), ("كتاب", 0.90), ("كتاب", 0.88)])
    ]
    result = select_lines({"lines": [{"choices": options}]}, db)
    assert result["text"] == "كتاب" and result["lines"][0]["review"]
    db.execute.assert_called_once()


def test_paragraph(monkeypatch):
    monkeypatch.delenv("TRANSLATION_URL", raising=False)
    with patch("backend.api.translate", return_value="текст") as tr, patch("backend.api.connect"):
        translation(Text(text="قرأ الطالب\nالكتاب.\nمرحبا"), uid=1, paragraph=True)
        tr.assert_called_once_with("قرأ الطالب الكتاب.\nمرحبا")


def test_hybrid_benchmark_counts_missing_answers(tmp_path):
    from experiments import bench_hybrid
    db = MagicMock()
    (tmp_path / "test.txt").write_text("a.png\tكتاب\nb.png\tكتاب\n", encoding="utf-8")
    (tmp_path / "inference.pdiparams").write_bytes(b"fixture")
    for filename in ("a.png", "b.png"):
        Image.new("RGB", (100, 25), "white").save(tmp_path / filename)
    predictions = [{"lines": [{"choices": [{"source": "V1", "confidence": .9, "text": "كتاب"}]}]},
                   {"lines": []}]
    with patch.object(bench_hybrid, "available", return_value=[("Базовая", tmp_path), ("V1", tmp_path)]), \
         patch.object(bench_hybrid, "process", side_effect=predictions):
        scores = bench_hybrid.measure(db, tmp_path, 250)["metrics"]
    assert scores["Базовая"]["CER"] == 1
    assert scores["hybrid"]["exact"] == 1
    assert scores["hybrid"]["lines"] == scores["V1"]["lines"] == 2
