"""Conexão com o PostgreSQL (uma conexão por requisição, via flask.g)."""
import os

import psycopg
from psycopg.rows import dict_row
from flask import g


def database_url():
    return os.environ.get(
        "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/presethub"
    )


def get_conn():
    if "db" not in g:
        g.db = psycopg.connect(database_url(), row_factory=dict_row)
    return g.db


def close_conn(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, params=None):
    """SELECT que devolve uma lista de dicionários."""
    with get_conn().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def query_one(sql, params=None):
    with get_conn().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def run_sql_file(conn, path):
    with open(path, encoding="utf-8") as f:
        conn.execute(f.read())
