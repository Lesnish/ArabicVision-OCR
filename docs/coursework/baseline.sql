-- Test DB only. Restore schema.sql after benchmarking.
CREATE OR REPLACE FUNCTION av_suggest(q text)
RETURNS TABLE (word text, ru text, edits integer, sim real, frequency real)
LANGUAGE plpgsql STABLE STRICT AS $$
BEGIN
    IF char_length(q) NOT BETWEEN 2 AND 64 THEN RETURN; END IF;
    RETURN QUERY
        SELECT d.word, d.ru, 0, 1::real, d.frequency
        FROM dictionary d WHERE d.word = q;
    IF FOUND THEN RETURN; END IF;

    RETURN QUERY
    WITH candidates AS MATERIALIZED (
        SELECT d.word, d.ru, d.frequency, similarity(d.word,q) AS sim
        FROM dictionary d
        WHERE char_length(d.word) <= 64
        ORDER BY d.word <-> q LIMIT 120
    ), ranked AS (
        SELECT c.*, levenshtein(c.word,q) AS edits FROM candidates c
    )
    SELECT r.word,r.ru,r.edits,r.sim,r.frequency FROM ranked r
    WHERE r.edits <= least(2,greatest(1,char_length(q)/4))
    ORDER BY r.edits, (r.ru <> '') DESC, (r.sim+r.frequency*.04) DESC, r.word
    LIMIT 3;
END;
$$;
