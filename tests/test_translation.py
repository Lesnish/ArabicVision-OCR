from types import SimpleNamespace
from unittest.mock import patch
import secrets
import pytest
from fastapi.testclient import TestClient

from backend import api as app
from backend.translation import nllb as tr


def test_source_and_layout():
    assert tr.clean_source("  \u200fﻛـﺘﺎﺏ  ، كُتُب ") == "كتاب، كُتُب"
    assert tr.join_paragraphs("ذهب إلى\r\nالمدرسة.  \nمرحبا\n \nمدينة\n• سطر") == "ذهب إلى المدرسة.\nمرحبا\n\nمدينة\n• سطر"
    def tokens(x):
        return SimpleNamespace(input_ids=x.split())
    a, b = "نص " * 199 + "نص.", "كتاب " * 100
    assert list(tr.chunks(a+" "+b, tokens)) == [a, b.strip()]
    with pytest.raises(ValueError):
        list(tr.chunks("س"*300, lambda x: SimpleNamespace(input_ids=list(x))))


def test_numbers_and_candidates():
    assert not tr.problems("٢٠٢٦", "2026")
    assert tr.problems("١٢:٣٠", "13:30")
    class Tok:
        def __call__(self, x, **kw):
            return {}
        def convert_tokens_to_ids(self, name):
            return 1
        def batch_decode(self, *args, **kw):
            return ["В 8:00.", "В 9:00.", "В 9:00.", ""]
    model = SimpleNamespace(generate=lambda **kw: [])
    assert tr.generate_choices("في ٩:٠٠", Tok(), model) == ["В 9:00."]
    assert tr.generate_choices("2026", Tok(), model) == ["2026"]


def test_repeated_and_blank_lines():
    enc = lambda x: SimpleNamespace(input_ids=x.split())
    with patch("backend.translation.nllb.load", return_value=(enc, None)), patch(
        "backend.translation.nllb.generate_choices", return_value=["Книга", "Книжка"]
    ) as call:
        assert tr.translate("كتاب\n\nكتاب") == "Книга\n\nКнига"
        assert call.call_count == 1
        with pytest.raises(ValueError):
            tr.translate("كتاب\n"*61)


def test_revisions_are_private(monkeypatch):
    monkeypatch.delenv("TRANSLATION_URL", raising=False)
    with TestClient(app.app) as c:
        def register():
            assert c.post("/account/register", json=dict(login=secrets.token_hex(6),
                          password=secrets.token_hex(10))).is_success
        register()
        with patch("backend.api.translate_details", return_value=dict(result="Книга", segments=[])):
            r = c.post("/translate?variants=true", json={"text":"كتاب"}).json()
        url = f"/history/{r['id']}/revision"
        assert c.post(url, json=dict(result="Книжка")).is_success
        assert c.get("/history").json() == [["كتاب","Книжка"]]
        c.post("/logout")
        assert c.post(url, json=dict(result="X")).status_code == 401
        register()
        assert c.post(url, json=dict(result="X")).status_code == 404


def test_second_pass_filters_suspect_hypothesis():
    with patch("backend.translation.nllb.decode", side_effect=[["Сделать вчера"], ["Вчера он сделал это."]]) as d:
        assert tr.generate_choices("فعل ذلك أمس", None, None) == [
            "Вчера он сделал это."]
        assert d.call_args.args[0] == "فعل ذلك أمس."


def test_split_service_alternatives(monkeypatch):
    from backend.inference import translation_service
    with TestClient(translation_service) as service, patch(
        "backend.inference.translate_details", return_value={"result":"Текст", "segments":[]}
    ) as details:
        response = service.post("/run", json={"text":"نص", "variants":True})
        assert response.json() == {"result":"Текст", "segments":[]}
        details.assert_called_once_with("نص")


def test_context_and_negation():
    with patch("backend.translation.nllb.decode", return_value=["Вчера исследователь сохранил поиск."]):
        assert tr.generate_choices("حفظ الباحث البحث أمس", None, None) == [
            "Вчера исследователь сохранил исследование.",
            "Вчера исследователь сохранил поиск.",
        ]
    assert tr.contextual_options("حفظ الباحث البحث عن الفندق", "Он сохранил поиск.") == "Он сохранил поиск."
    assert tr.contextual_options("جاء يوسف", "Пришёл Йосеф.") == "Пришёл Юсуф."
    assert tr.problems("لم يسافر", "Он уехал.")
    assert not tr.problems("لن أسافر", "Я не поеду.")
    assert tr.problems("١٢ ٣", "123")
    assert not tr.problems("١٢:٣٠", "12:30")


def test_reading_alternatives_and_suspicious_repetition():
    options = ["Студент читал текст вчера.", "Студент прочитал текст вчера."]
    with patch("backend.translation.nllb.decode", return_value=options):
        assert tr.generate_choices("قرأ الطالب النص أمس", None, None) == options[::-1]
        assert tr.generate_choices("قرأ الطالب النص طوال يوم أمس", None, None) == options
    assert tr.problems("حفظ الباحث البحث عن الفندق.", "Сохраняйте поисковый поиск отеля.")
    assert tr.contextual_options("ذهب خالد", "Калед ушёл.") == "Халид ушёл."
