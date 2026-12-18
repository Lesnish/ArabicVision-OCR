-- Separate robustness test. No persistent tables, no user history.
BEGIN READ ONLY;
SET LOCAL jit = off;
WITH words AS (
 SELECT word AS target FROM dictionary WHERE length(word) BETWEEN 5 AND 9
 ORDER BY md5('edges-61:' || word) LIMIT 100
), trials AS (
 SELECT target, kind, q FROM words CROSS JOIN LATERAL (VALUES
 ('drop_first', substr(target,2)),
 ('drop_last', left(target,-1)),
 ('add_first', 'ت'||target),
 ('add_last', target||'ت')
 ) AS e(kind,q)
), ranked AS MATERIALIZED (
 SELECT t.*, EXISTS(SELECT FROM dictionary d WHERE d.word=t.q) AS protected,
   (SELECT min(r.ordinality) FROM av_suggest(t.q) WITH ORDINALITY AS r
    WHERE r.word=t.target) AS pos
 FROM trials t
)
SELECT coalesce(kind,'total') AS kind, count(*) AS trials,
 count(*) FILTER(WHERE protected) AS protected_exact,
 count(*) FILTER(WHERE pos=1) AS top1,
 count(*) FILTER(WHERE pos<=3) AS top3,
 count(*) FILTER(WHERE pos IS NULL AND NOT protected) AS other_misses
FROM ranked GROUP BY ROLLUP(kind) ORDER BY kind NULLS LAST;
ROLLBACK;
