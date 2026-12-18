import re
import unicodedata
import os
from functools import lru_cache
from threading import Lock

lock = Lock()


@lru_cache(maxsize=1)
def load():
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    torch.set_num_threads(3)
    model = os.getenv("NLLB_MODEL", "facebook/nllb-200-distilled-600M")
    return AutoTokenizer.from_pretrained(
        model, src_lang="arb_Arab"
    ), AutoModelForSeq2SeqLM.from_pretrained(model, weights_only=True).eval()


# Keep diacritics (they can disambiguate verbs), strip decorative elongation
# and invisible direction controls that commonly accompany copied OCR text.
def clean_source(text):
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[\ufb50-\ufdff\ufe70-\ufefc]",
                  lambda m: unicodedata.normalize("NFKC", m.group()), text)
    text = re.sub(r"[ـ\u061c\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    return re.sub(r" +([،؛؟!.,:])", r"\1", text).strip()


def join_paragraphs(text):
    """Unwrap OCR line breaks but keep paragraph, list and sentence boundaries."""
    result = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            if result and result[-1]:
                result.append("")
        elif (result and result[-1]
              and not re.search(r'[.!؟?…۔]["»”)]?$', result[-1])
              and not re.match(r"^(?:[-•–*]|\d+[.)])\s", line)):
            result[-1] += " " + line
        else:
            result.append(line)
    return "\n".join(result).strip()


def chunks(text, tokenizer):
    """Prefer complete sentences. Split oversize sentences at a word boundary."""
    def fits(s):
        return len(tokenizer(s).input_ids) <= 256

    for line in text.splitlines():
        line = " ".join(line.split())
        if not line:
            continue
        if fits(line):
            yield line
            continue
        current = ""
        for sentence in re.split(r"(?<=[.!?؟۔])\s+", line):
            trial = (current + " " + sentence).strip()
            if fits(trial):
                current = trial
                continue
            if current:
                yield current
            words = sentence.split()
            while words and not fits(" ".join(words)):
                lo, hi = 0, len(words)
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    if fits(" ".join(words[:mid])):
                        lo = mid
                    else:
                        hi = mid
                if lo == 0:
                    raise ValueError("Слишком длинное слово. Проверьте пробелы в исходном тексте.")
                yield " ".join(words[:lo])
                words = words[lo:]
            current = " ".join(words)
        if current:
            yield current


def digits(s):
    return "".join(str(unicodedata.decimal(c)) for c in s if c.isdecimal())


def number_groups(text):
    # Compare number boundaries too: 12 and 3 must not silently become 123.
    return [digits(group) for group in re.findall(r"\d+", text)]


def plain_arabic(text):
    return re.sub(r"[\u064b-\u065f\u0670]", "", text)


def contextual_options(source, value):
    """Offer conservative Russian variants, preserving the original hypotheses."""
    arabic = plain_arabic(source)
    if re.search(r"\bيوسف\b", arabic):
        value = re.sub(r"\b(?:Йосеф|Йосиф|Иосиф|Юсеф)(а|у|ом|е)?\b", r"Юсуф\1", value)
    if re.search(r"\bخالد\b", arabic):
        value = re.sub(r"\b(?:Калед|Халед)(а|у|ом|е)?\b", r"Халид\1", value)
    # Search and research share a spelling. Restrict changes to academic
    # collocations, never touch searches for something or search engines.
    if (re.search(r"\b(?:الباحث|الباحثة|الباحثون|البحث العلمي|البحث الجامعي)\b", arabic)
            and re.search(r"\bالبحث\b", arabic)
            and not re.search(r"\b(?:عن|محرك|محركات|الإنترنت|الانترنت|الويب|نتائج)\b", arabic)):
        value = re.sub(r"\b(сохранил[аи]?|опубликовал[аи]?|завершил[аи]?|представил[аи]?) поиск(?=[.!?]|$)",
                       r"\1 исследование", value, flags=re.I)
    return value


def problems(source, result):
    warnings = []
    if number_groups(source) != number_groups(result):
        warnings.append("Сверьте числа с оригиналом")
    if re.search(r"[ء-ي]", source) and not re.search("[А-Яа-яЁё]", result):
        warnings.append("Проверьте язык перевода")
    if re.search(r"\b((?:\w+[ ,]+){2,6})\1\1", result.lower()):
        warnings.append("В переводе возможен повтор")
    if (re.search(r"(?:^|\s)(?:أمس|بالأمس|البارحة)(?:[.!؟،]|\s|$)", source)
            and re.match(r"^[А-Яа-яЁё]+ть(?:ся)?\b", result, re.I)):
        warnings.append("Проверьте время глагола")
    if source.endswith(("؟", "?")) and "?" not in result:
        warnings.append("Проверьте вопросительную форму")
    arabic = plain_arabic(source)
    if (re.search(r"\b(?:لم|لن|ليس|ليست|لسنا|ليسوا)\b", arabic)
            and not re.search(r"\b(?:не|ни|нет|нельзя|без|никогда|никто|ничего)\b", result, re.I)):
        warnings.append("Сверьте отрицание с оригиналом")
    if re.search(r"\bخالد\b", arabic) and re.search(r"\bХадид\w*\b", result):
        warnings.append("Сверьте имя خالد (Халид)")
    if re.search(r"\bпоисков\w+\s+поиск\w*\b", result, re.I):
        warnings.append("Сверьте значение слова «поиск» и возможный повтор")
    if (re.search(r"\b(?:الباحث|الباحثة)\b", arabic)
            and not re.search(r"исследовател|уч[её]н|соискател|искател", result, re.I)):
        warnings.append("Проверьте, кто выполняет действие")
    return warnings


def decode(text, tokenizer, model):
    if not re.search(r"[ء-ي\u066e-\u06d3]", text):
        return [text]
    batch = tokenizer(text, return_tensors="pt")
    out = model.generate(
        **batch,
        forced_bos_token_id=tokenizer.convert_tokens_to_ids("rus_Cyrl"),
        num_beams=4, num_return_sequences=4, early_stopping=True,
        max_new_tokens=384,
    )
    decoded = tokenizer.batch_decode(out, skip_special_tokens=True)
    return [re.sub(r" +([.,?!])", r"\1", t.strip()) for t in decoded if t.strip()]


def generate_choices(text, tokenizer, model):
    decoded = decode(text, tokenizer, model)
    # Punctuation can change the reading of isolated OCR lines. Retry only
    # a suspect line and keep the original hypotheses for manual selection.
    if (decoded and problems(text, decoded[0]) and len(text.split()) >= 3
            and not text.endswith((".", "!", "؟", "?", "،", ":", "؛"))):
        decoded += decode(text + ".", tokenizer, model)
    unique = list(dict.fromkeys(
        variant for raw in decoded for variant in (contextual_options(text, raw), raw)
    ))
    if not unique:
        raise ValueError("Пустой перевод. Попробуйте сократить фрагмент.")
    def priority(candidate):
        # Soft preferences only when a plausible alternative was decoded.
        arabic = plain_arabic(text)
        penalty = 0
        if re.search(r"\bلن\b", arabic) and re.search(r"\bне \w+(?:ается|яется)\b", candidate, re.I):
            penalty += 1
        if (re.search(r"\bقرأ\b", arabic) and re.search(r"\bأمس\b", arabic)
                and not re.search(r"\b(?:كان|لم|طوال|كل|منذ)\b", arabic)
                and any(re.search(r"\bпрочитал[аи]?\b", s, re.I) for s in unique)
                and re.search(r"\bчитал[аи]?\b", candidate, re.I)):
            penalty += 1
        return len(problems(text, candidate)), penalty

    ranked = sorted(unique, key=priority)
    # Hide punctuation-only duplicates and risky alternatives when clean
    # candidates exist. Keep a warning on the best option if none passed.
    seen, options = set(), []
    for value in ranked:
        if options and problems(text, value):
            continue
        key = value.casefold().replace("ё", "е").strip(" .")
        if key not in seen:
            options.append(value)
            seen.add(key)
    return options[:4]


def translate_details(text):
    source = clean_source(text)
    if not source:
        raise ValueError("Введите текст")
    with lock:
        tokenizer, model = load()
        lines = []
        for line in source.splitlines():
            parts = list(chunks(line, tokenizer))
            if not parts:
                if lines and lines[-1]:
                    lines.append([])
                continue
            lines.append(parts)
        if sum(map(len, lines)) > 60:
            raise ValueError("Разбейте текст на части до 60 строк")
        cache = {}
        segments = []
        for line in lines:
            if not line:
                segments.append({"source": "", "choices": [""], "warnings": []})
            for index, part in enumerate(line):
                if part not in cache:
                    cache[part] = generate_choices(part, tokenizer, model)
                choices = cache[part]
                segments.append(dict(source=part, choices=choices, continuation=index > 0,
                                     warnings=problems(part, choices[0])))
        result = "".join((" " if s.get("continuation") else "\n") + s["choices"][0]
                         for s in segments).strip()
        return {"result": result, "segments": segments}


def translate(text):
    return translate_details(text)["result"]
