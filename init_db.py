"""Cria as tabelas e carrega os dados iniciais (scripts das seções 7 e 8).

Uso:  python init_db.py            (usa a variável DATABASE_URL)
ATENÇÃO: apaga e recria todas as tabelas do PresetHub.
"""
from pathlib import Path

import psycopg

from presethub.db import database_url, run_sql_file

PASTA_SQL = Path(__file__).parent / "sql"


def inicializar(url=None):
    with psycopg.connect(url or database_url()) as conn:
        run_sql_file(conn, PASTA_SQL / "01_schema.sql")
        run_sql_file(conn, PASTA_SQL / "02_carga.sql")


if __name__ == "__main__":
    inicializar()
    print("Banco criado e carregado com sucesso.")
