"""Small local regression set. Does not read the user's history."""
import json
from datetime import datetime
from pathlib import Path
from backend.translation.nllb import load, translate_details, join_paragraphs

CASES = [
    "حفظ الباحث البحث أمس",
    "قرأ الصديق المثال أمس",
    "مرحبا كيف حالك اليوم",
    "غادر القطار في الساعة ١٢:٣٠",
    "أين تقع المكتبة؟",
    "لم يذهب خالد إلى المدرسة اليوم",
    "ذهب الطالب إلى المكتبة\nلقراءة كتاب جديد.",
    "يجب تقديم الطلب\nقبل ١٥ مارس.",
    "الطــالب يقرأ الكتاب.",
    "وصلنا إلى دبي صباح اليوم.\n\nالسلام عليكم",
]


def baseline(text):
    tokenizer, model = load()
    result = []
    for line in text.splitlines():
        if line.strip():
            out = model.generate(**tokenizer(" ".join(line.split()), return_tensors="pt"),
                forced_bos_token_id=tokenizer.convert_tokens_to_ids("rus_Cyrl"),
                num_beams=4, early_stopping=True, max_new_tokens=384)
            result.append(tokenizer.decode(out[0], skip_special_tokens=True))
    return "\n".join(result)


if __name__ == "__main__":
    path = Path("artifacts") / datetime.now().strftime("translation-%Y%m%d-%H%M%S.jsonl")
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        for i, text in enumerate(CASES, 1):
            row = dict(source=text, before=baseline(text),
                       after=translate_details(join_paragraphs(text)))
            print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
            print(i, "/", len(CASES), path, flush=True)
