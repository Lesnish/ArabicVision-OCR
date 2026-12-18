"""Shared connection factory for the API and command-line experiments."""

import os

import psycopg


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"])
