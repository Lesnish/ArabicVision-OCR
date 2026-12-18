"""Arabic normalization, reproducible vocabulary import and ranked hints."""

import re
import unicodedata
from backend.database.statements import sql

TOKEN = re.compile(r"[ء-غف-ْپچگکھیـ]+")
VERSION = "wordfreq-3.1.1-ar-30000-v1"


def normalize(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFKC", s)
        if c != "ـ" and unicodedata.category(c) != "Mn"
    )


def populate(db):
    db.execute(sql("lock_import"))
    if db.execute(sql("is_loaded"), (VERSION,)).fetchone():
        return
    from wordfreq import top_n_list, zipf_frequency

    words = {}
    for raw in top_n_list("ar", 45000):
        w = normalize(raw)
        if 2 <= len(w) <= 32 and TOKEN.fullmatch(w):
            words.setdefault(w, zipf_frequency(raw, "ar"))
        if len(words) >= 30000:
            break
    db.execute(sql("staging"))
    with db.cursor().copy(sql("copy")) as cp:
        for item in words.items():
            cp.write_row(item)
    db.execute(sql("import_words"))
    db.execute(sql("record_import"), (VERSION,))
    db.execute(sql("analyze"))


def lookup(db, word):
    rows = db.execute(sql("lookup_gloss"), (word,)).fetchall()
    if len(word) >= 4 and (not rows or rows[0][2] != 0):
        rows = list(db.execute(sql("split_words"), (word,)).fetchall()) + list(rows)
    return [
        dict(
            word=w, ru=r, edits=e, similarity=round(float(s), 3), frequency=round(f, 2)
        )
        for w, r, e, s, f in rows
    ]


def suggest(db, text):
    result = {}
    cache = {}
    for token in dict.fromkeys(TOKEN.findall(text)):
        w = normalize(token)
        if not 2 <= len(w) <= 64:
            continue
        if w not in cache:
            cache[w] = lookup(db, w)
        if cache[w]:
            result[token] = cache[w]
    return result
