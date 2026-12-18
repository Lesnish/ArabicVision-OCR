-- name: lock_import
SELECT pg_advisory_xact_lock(610024);

-- name: is_loaded
SELECT 1 FROM lexicon_imports WHERE version=%s;

-- name: staging
CREATE TEMP TABLE incoming (word text, frequency real) ON COMMIT DROP;

-- name: copy
COPY incoming FROM STDIN;

-- name: import_words
INSERT INTO dictionary(word,ru,frequency)
 SELECT word,'',frequency FROM incoming ON CONFLICT(word) DO UPDATE SET frequency=excluded.frequency;

-- name: record_import
INSERT INTO lexicon_imports(version) VALUES (%s);

-- name: analyze
ANALYZE dictionary;

-- name: lookup
SELECT * FROM av_suggest(%s);

