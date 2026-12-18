-- name: split_words
SELECT * FROM av_split(%s)

-- name: lookup_gloss
WITH q AS (SELECT %s::text AS token),
hits AS (SELECT h.* FROM q, LATERAL av_suggest(q.token) WITH ORDINALITY AS h)
SELECT h.word,coalesce(nullif(h.ru,''),g.meaning,''),h.edits,h.sim,h.frequency
FROM hits h LEFT JOIN av_glossary g ON g.word=h.word ORDER BY h.ordinality
