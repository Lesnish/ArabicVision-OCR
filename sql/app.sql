-- name: session_owner
SELECT uid FROM sessions WHERE token=%s AND expires>now();

-- name: register
INSERT INTO users(login,password_hash) VALUES(%s,%s) ON CONFLICT DO NOTHING RETURNING id;

-- name: login
SELECT id,password_hash FROM users WHERE login=%s FOR UPDATE;

-- name: update_password
UPDATE users SET password_hash=%s WHERE id=%s;

-- name: close_sessions
DELETE FROM sessions WHERE uid=%s;

-- name: new_session
INSERT INTO sessions(uid,token) VALUES(%s,%s);

-- name: logout
DELETE FROM sessions WHERE token=%s;

-- name: username
SELECT login FROM users WHERE id=%s;

-- name: size
SELECT entries FROM av_dictionary_stats;

-- name: save_translation
INSERT INTO history(uid,source,result,paragraph) VALUES(%s,%s,%s,%s) RETURNING id;

-- name: revise_translation
UPDATE history SET result=%s,revised_at=now() WHERE id=%s AND uid=%s RETURNING id;

-- name: history
SELECT source,result FROM history WHERE uid=%s ORDER BY id DESC LIMIT 20;

-- name: history_page
SELECT id,source,result,created,favorite,paragraph FROM history
WHERE uid=%s AND (NOT %s OR favorite)
  AND id < coalesce(%s::bigint,9223372036854775807)
  AND (strpos(lower(source),lower(%s))>0 OR strpos(lower(result),lower(%s))>0)
ORDER BY id DESC LIMIT 21;

-- name: history_star
UPDATE history SET favorite=%s WHERE uid=%s AND id=%s RETURNING id;

-- name: history_delete
DELETE FROM history WHERE uid=%s AND id=%s RETURNING id;

-- name: remembered_translation
SELECT result FROM history WHERE uid=%s AND source=%s AND paragraph=%s
AND revised_at IS NOT NULL ORDER BY revised_at DESC,id DESC LIMIT 1;

-- name: gloss_count
SELECT count(*) FROM dictionary d LEFT JOIN av_glossary g USING(word)
WHERE d.ru<>'' OR g.meaning IS NOT NULL;


-- name: expire_legacy_sessions
DELETE FROM sessions s USING users u WHERE s.uid=u.id AND u.password_hash NOT LIKE 's2:%';
