"""Run after npm run build with Python Playwright and Chromium. No live DB needed."""
import os
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
AR = ["سمع يوسف العنوان اليوم", "قرأ الصديق المثال أمس", "اختار محمد البحث في المدرسة",
      "حفظ الباحث البحث أمس", "وجد الطبيب العنوان في الفصل"]
RU = ["Сегодня Юсуф услышал адрес.", "Вчера друг прочитал пример.",
      "Мухаммад выбрал исследование в школе.", "Вчера исследователь сохранил исследование.",
      "Врач нашёл адрес в классе."]
BOXES = [[20, 3, 96, 16], [47, 22, 96, 34], [4, 39, 96, 55],
         [15, 60, 96, 76], [35, 82, 96, 94]]
saved = []


def mock(route):
    path = urlparse(route.request.url).path
    files = {"/": "index.html", "/ui.js": "ui.js", "/ui.css": "ui.css", "/page.png": "examples/page.png"}
    if path in files:
        return route.fulfill(path=ROOT / files[path])
    if path == "/me":
        return route.fulfill(json=dict(login="demo", words=30000, versions=["V1", "V2", "V3"]))
    if path == "/ocr":
        lines = [dict(text=t, box=[round(v * scale) for v, scale in zip(b, [6.81,5.73,6.81,5.73])]) for t, b in zip(AR, BOXES)]
        lines[1].update(review=True, source="V1", choices=[
            dict(source="V1", text=AR[1]), dict(source="V2", text=AR[1].replace(" ", "", 1))])
        return route.fulfill(json=dict(text="\n".join(AR), engine="Гибрид · пример", ms=1268,
                                       lines=lines, width=681, height=573))
    if path == "/translate":
        segments = [dict(source=a, choices=[r], warnings=[]) for a, r in zip(AR, RU)]
        segments[1]["choices"].append("Друг читал пример вчера.")
        return route.fulfill(json=dict(id=7, result="\n".join(RU), segments=segments))
    if path == "/history/7/revision":
        saved.append(route.request.post_data_json["result"])
        return route.fulfill(json={})
    if path == "/history/page":
        return route.fulfill(json=dict(items=[dict(id=7, source="\n".join(AR), result=saved[-1],created="2026-12-17T10:00:00Z", favorite=False,paragraph=False)],next=None))
    route.fulfill(status=404)


def check(p):
    def btn(name):
        p.get_by_role("button", name=name, exact=True).first.click()

    def shot(name):
        if os.getenv("AV_SCREENSHOTS"):
            p.evaluate("document.fonts.ready")
            p.screenshot(path=os.path.join(os.environ["AV_SCREENSHOTS"], name+".jpg"),
                         quality=92, full_page=not p.locator("dialog").count())

    errors = []
    p.on("pageerror", lambda err: errors.append(str(err)))
    p.route("**/*", mock)
    p.set_default_timeout(5000)
    p.goto("http://arabicvision.test/")
    btn("Попробовать на примере")
    p.locator("select").first.select_option("auto-hybrid")
    btn("Распознать")
    p.locator(".launch").click()
    p.locator(".picks button").last.click()
    assert p.locator(".proof input").input_value() != AR[1]
    p.locator(".picks button").first.click()
    btn("Применить")
    btn("Перевести")
    p.locator(".readBook").wait_for()
    p.evaluate("document.fonts.ready")
    p.locator(".outputpanel .syncRows button").nth(1).click()
    assert p.locator(".sheet [aria-pressed=true]").get_attribute("aria-label").endswith("2")
    shot("ArabicVision_Translate")
    p.locator(".launch").click()
    btn("Увеличить")
    btn("Уменьшить")
    shot("ArabicVision_OCR")
    long = RU[1] + " " + RU[1] * 5
    p.locator(".proof textarea").fill(long)
    btn("Применить")
    p.wait_for_function("""() => {
        const tops = selector => [...document.querySelectorAll(selector+' .syncRows button')]
          .map(el=>el.getBoundingClientRect().top);
        const a=tops('.inputpanel'), b=tops('.outputpanel');
        return a.length===5 && a.every((v,i)=>Math.abs(v-b[i])<1)
    }""")
    p.locator(".launch").click()
    p.locator(".proof textarea").fill("Вчера друг прочёл пример.")
    btn("К переводу")
    btn("Читать")
    btn("Увеличить шрифт")
    p.locator(".pair").nth(2).click()
    shot("ArabicVision_Reading")
    for w in (360, 390, 768, 1060, 1440):
        p.set_viewport_size(dict(width=w, height=900))
        for mode in ("reader", "studio"):
            assert p.evaluate("document.querySelector('dialog').scrollWidth<=innerWidth")
            p.keyboard.press("Escape")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            p.locator(".launch" if mode == "reader" else ".readBook").click()
    btn("К переводу")
    btn("Сохранить в истории")
    p.get_by_role("alert").wait_for()
    assert saved[-1].splitlines()[1] == "Вчера друг прочёл пример."
    btn("Закрыть")
    btn("История")
    btn("Открыть в переводчике")
    btn("Читать")
    assert p.locator(".pair").count() == 5
    btn("К переводу")
    btn("Редактировать текст")
    p.locator(".inputpanel textarea").fill("نص")
    btn("Перевести")
    btn("Читать")
    assert p.locator(".whole").count() == 1
    assert not errors, errors
    print("Workspace UI OK")


def check_password_change(p):
    import secrets
    current, replacement = secrets.token_hex(5), secrets.token_hex(16)
    changed = False

    def account(route):
        nonlocal changed
        path = urlparse(route.request.url).path
        if path == "/me" and not changed:
            return route.fulfill(status=401, json={})
        if path == "/account/login":
            data = route.request.post_data_json
            assert data["password"] == current
            if "new_password" not in data:
                return route.fulfill(status=403, json={"detail": "Смените пароль"})
            assert data["new_password"] == replacement
            changed = True
            return route.fulfill(json={"login": "demo"})
        return mock(route)

    p.route("**/*", account)
    p.goto("http://localhost:8000/")
    p.locator('input[name="login"]').fill("demo")
    p.locator('input[name="password"]').fill(current)
    submit = p.get_by_role("button", name="Войти", exact=True)
    submit.click()
    p.locator('input[name="new_password"]').fill(replacement)
    submit.click()
    p.locator(".username").wait_for(state="attached")
    assert changed


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        check(browser.new_page(viewport=dict(width=1440, height=980)))
        check_password_change(browser.new_page())
        browser.close()
