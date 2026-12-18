-- PostgreSQL 17. Run after dictionary import. Only temporary objects.
BEGIN;
SET LOCAL jit = off;
CREATE TEMP TABLE trials AS
WITH words AS (
 SELECT word AS w, 2 + (ascii(left(word,1)) % (length(word)-3)) AS i
 FROM dictionary WHERE length(word) BETWEEN 5 AND 9
 ORDER BY md5('61:' || word) LIMIT 100
), parts AS (
 SELECT w, left(w,i-1) AS a, substr(w,i,1) AS b, substr(w,i+1,1) AS c,
        substr(w,i+2) AS d, CASE substr(w,i,1) WHEN 'ت' THEN 'ب' ELSE 'ت' END AS x
 FROM words
)
SELECT w, kind,q FROM parts CROSS JOIN LATERAL (VALUES
 ('delete',a||c||d),('replace',a||x||c||d),('insert',a||x||b||c||d),
 ('swap',a||c||b||d)) AS errors(kind,q) WHERE q<>w
UNION ALL
SELECT w||' '||lead_word,'space',w||lead_word FROM (
 SELECT w, lead(w,1,first_word) OVER (ORDER BY w COLLATE "C") AS lead_word
 FROM (SELECT w, min(w COLLATE "C") OVER () AS first_word FROM words) s
) pairs;
CREATE TEMP TABLE runs(method text, kind text, pos int, elapsed_ms numeric);
DO $$
DECLARE
 t record;
 m text;
 hits text[];
 started timestamptz;
BEGIN
 FOR t IN SELECT * FROM trials ORDER BY md5(q||kind) LOOP
  FOREACH m IN ARRAY CASE WHEN t.kind='space' THEN ARRAY['split']
      ELSE ARRAY['exact','trigram','edit','hybrid','bounded'] END LOOP
   started := clock_timestamp();
   CASE m
    WHEN 'exact' THEN hits := ARRAY(SELECT word FROM dictionary WHERE word=t.q);
    WHEN 'trigram' THEN hits := ARRAY(SELECT word FROM dictionary ORDER BY word <-> t.q LIMIT 3);
    WHEN 'edit' THEN hits := ARRAY(SELECT word FROM dictionary ORDER BY levenshtein(word,t.q), frequency DESC,word LIMIT 3);
    WHEN 'hybrid' THEN hits := ARRAY(SELECT word FROM av_suggest_knn(t.q));
    WHEN 'bounded' THEN hits := ARRAY(SELECT word FROM av_suggest(t.q));
    WHEN 'split' THEN hits := ARRAY(SELECT word FROM av_split(t.q));
   END CASE;
   INSERT INTO runs VALUES(m,t.kind,array_position(hits,t.w),1000*extract(epoch FROM clock_timestamp()-started));
  END LOOP;
 END LOOP;
END $$;
SELECT method, coalesce(kind,'total') AS error_type, count(*) AS n,
 count(*) FILTER(WHERE pos=1) AS top1,
 count(*) FILTER(WHERE pos BETWEEN 1 AND 3) AS in_list,
 round((percentile_cont(.5) WITHIN GROUP (ORDER BY elapsed_ms))::numeric,3) AS median_ms
FROM runs GROUP BY GROUPING SETS ((method,kind),(method))
ORDER BY method,error_type;
ROLLBACK;
