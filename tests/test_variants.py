from unittest.mock import patch
from PIL import Image
from backend.ocr import document


def test_model_routing():
    page = Image.new("RGB", (128, 48), "white")
    for suffix, expected in [
        ("", document.REC),
        ("-trained", document.TRAINED),
        ("-adapt", document.ADAPTED),
    ]:
        for mode in ("auto", "line"):
            with (
                patch.object(
                    document, "boxes", return_value=[[0, 0, 128, 48]]
                ) as boxes,
                patch.object(document, "recognize", return_value="كتاب") as rec,
            ):
                result = document.process(page, mode + suffix, False)
                assert rec.call_args.args[0] == expected
                assert boxes.called == (mode == "auto")
                assert result["text"] == "كتاب"
