#!/bin/sh
set -eu
umask 077
check() {
    PGPASSWORD="$(cat /run/secrets/db_password)" psql -X -w -h 127.0.0.1 \
      -U postgres -d vision -v ON_ERROR_STOP=1 -Atc 'SELECT 1' >/dev/null
}
case "$1" in
 check) check ;;
 backup)
    pg_dump -w -U postgres -Fc -f /tmp/av-before-rotation.dump vision
    pg_restore -l /tmp/av-before-rotation.dump >/dev/null
    ;;
 rotate)
    key="$(cat /run/secrets/db_password)"
    [ "${#key}" = 64 ] || exit 2
    case "$key" in *[!0-9a-f]*) exit 2;; esac
    printf '%s\n%s\n' "$key" "$key" |
      psql -X -w -U postgres -d vision -v ON_ERROR_STOP=1 -c '\password postgres'
    check
    rm -f /tmp/av-before-rotation.dump
    ;;
 *) exit 2 ;;
esac
