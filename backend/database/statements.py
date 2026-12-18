"""Load reviewed SQL by name. Values are bound separately by psycopg."""

from functools import lru_cache

from backend.paths import SQL


@lru_cache(maxsize=1)
def statements():
    result = {}
    for path in sorted(SQL.glob("*.sql")):
        for chunk in path.read_text(encoding="utf8").split("-- name: ")[1:]:
            name, query = chunk.strip().split("\n", 1)
            if name in result:
                raise ValueError(name)
            result[name] = query.strip()
    return result


def sql(name):
    return statements()[name]
