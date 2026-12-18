"""Generate reproducible Arabic line images and PaddleOCR recognition labels."""

import argparse
import itertools
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

groups = [
    "قرأ كتب راجع نسخ ترجم شرح حفظ سمع فهم أرسل شاهد اختار وجد نشر أخذ".split(),
    "الطالب المعلم المدير الباحث الكاتب الطبيب المهندس المترجم الزائر الصديق أحمد يوسف محمد عمر خالد".split(),
    "الكتاب النص الدرس الخبر التقرير السؤال الجواب المثال الدليل المقال الإعلان العنوان الطلب الخطاب البحث".split(),
    [
        "في البيت",
        "في المدرسة",
        "في الجامعة",
        "في المكتب",
        "في المساء",
        "في الصباح",
        "أمس",
        "اليوم",
        "قبل قليل",
        "بعد الظهر",
        "يوم الجمعة",
        "في المكتبة",
        "في الفصل",
        "في القطار",
        "في المدينة",
        "هذا الأسبوع",
    ],
]


def generate(root, n, fonts, *, varied=False, exclude=None):
    if not features.check("raqm"):
        raise RuntimeError("Pillow needs libraqm")
    rows = list(itertools.product(*groups))
    if not 10 <= n <= len(rows):
        raise ValueError("10..54000")
    rng = random.Random(61)
    rng.shuffle(rows)
    if varied:
        # Distinct vocabulary / order, without reusing the original sentence templates.
        rng.seed(612 if exclude is None else 613)
        words = sorted(
            set(" ".join(sum(groups, [])).split())
            | set(
                "هذا هذه الذي التي على من إلى عن وكان ثم وقال بين بعد قبل عند مع ذلك كان غير وقد العلم الناس أهل قال باب سنة كتاب صفحة جزء فصل الخبر القراءة اللغة العربية التاريخ المدينة".split()
            )
        )
        rows = []
        seen = set()
        while len(rows) < n:
            row = tuple(rng.choices(words, k=rng.randint(2, 8)))
            if (
                (exclude is None or " ".join(row) not in exclude)
                and row not in seen
                and len(" ".join(row)) <= 48
                and row[0] not in groups[0]
            ):
                rows.append(row)
                seen.add(row)
    root.mkdir(exist_ok=True, parents=True)
    for split, start, end in (
        [("train", 0, n)]
        if exclude is not None
        else [
            ("train", 0, n * 8 // 10),
            ("val", n * 8 // 10, n * 9 // 10),
            ("test", n * 9 // 10, n),
        ]
    ):
        folder = root / split
        folder.mkdir(exist_ok=True)
        with (root / (split + ".txt")).open("w", encoding="utf8") as out:
            for i in range(start, end):
                label = " ".join(rows[i])
                font = ImageFont.truetype(rng.choice(fonts), rng.randint(32, 54))
                x, y, r, b = font.getbbox(label, direction="rtl")
                im = Image.new("L", (r - x + 48, b - y + 36), rng.randint(220, 255))
                ImageDraw.Draw(im).text(
                    (24 - x, 18 - y),
                    label,
                    font=font,
                    fill=rng.randint(0, 65),
                    direction="rtl",
                )
                if varied:
                    # Include tighter line crops as produced by page detectors.
                    dx, dy = rng.randint(0, 23), rng.randint(0, 17)
                    im = im.crop((dx, dy, im.width - dx, im.height - dy))
                    im = im.resize(
                        (round(im.width * rng.uniform(0.8, 1.15)), im.height)
                    )
                im = im.rotate(
                    rng.uniform(-2, 2),
                    Image.Resampling.BICUBIC,
                    expand=True,
                    fillcolor=im.getpixel((0, 0)),
                )
                path = folder / f"{i}.jpg"
                im.filter(ImageFilter.GaussianBlur(rng.random())).save(
                    path, quality=rng.randint(55, 95)
                )
                if varied and (i + 1) % 500 == 0:
                    print(f"Generated {i + 1}/{n}", flush=True)
                print(path.relative_to(root).as_posix(), label, sep="\t", file=out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=1000)
    p.add_argument(
        "--fonts",
        nargs="+",
        default=[
            "NotoNaskhArabic-Regular.ttf",
            "NotoKufiArabic-Regular.ttf",
            "DejaVuSans.ttf",
        ],
    )
    p.add_argument("--out", type=Path, default=Path("data"))
    a = p.parse_args()
    generate(a.out, a.count, a.fonts)
