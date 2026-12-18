-- UTF-8. Run after the first successful startup of web.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '15s';
SELECT extname, extversion FROM pg_extension
 WHERE extname IN ('pg_trgm','fuzzystrmatch') ORDER BY 1;
SELECT * FROM av_dictionary_stats;
SELECT count(*) AS explained FROM dictionary d LEFT JOIN av_glossary g USING(word)
 WHERE coalesce(nullif(d.ru,''),g.meaning,'') <> '';
SELECT * FROM av_suggest('كتاب');
SELECT * FROM av_suggest('كتتب');
SELECT * FROM av_suggest('مدسرة');
SELECT levenshtein('مدسرة','مدرسة') AS edits,
       similarity('مدسرة','مدرسة') AS similarity;
SELECT * FROM av_split('كتابمدرسة');
SELECT * FROM av_split('كتاب');
-- Compare the two ranking functions, then inspect candidate selection separately.
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM av_suggest_knn('مدسرة');
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM av_suggest('مدسرة');
EXPLAIN (ANALYZE, BUFFERS)
SELECT word FROM dictionary ORDER BY word <-> 'مدسرة' LIMIT 120;
EXPLAIN (ANALYZE, BUFFERS)
SELECT word FROM dictionary
 WHERE (left(word,2)='مد' OR right(word,2)='رة')
   AND char_length(word) BETWEEN 3 AND 7
   AND levenshtein_less_equal(word,'مدسرة',1)<=1;
ROLLBACK;
