"""Shared connection factory for the API and command-line experiments."""

import os
from pathlib import Path

import psycopg


def connect():
    options = {}
    if path := os.getenv("DB_PASSWORD_FILE"):
        value = Path(path).read_text(encoding="utf-8").strip()
        if not value:
            raise RuntimeError("Empty database secret")
        options["password"] = value
    return psycopg.connect(os.environ["DATABASE_URL"], **options)
