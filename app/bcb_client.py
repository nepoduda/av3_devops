"""
Acesso ao banco (Postgres da Aiven) e carga do CSV.

Obs.: o nome do arquivo (bcb_client.py) foi mantido de propósito, porque o
pipeline (ci-cd.yml) confere a sintaxe dele. Aqui dentro agora só tem a
lógica dos NOSSOS dados: o arquivo dados/fato_violencia.csv.

Como funciona:
  1. Ao iniciar, o app cria as tabelas (init_db).
  2. Se a tabela fato_violencia estiver vazia, lê o CSV e grava no Postgres.
  3. O dashboard (app.py) só lê do Postgres.
"""

import os
import csv
from contextlib import contextmanager

import psycopg2
from psycopg2 import pool as psycopg2_pool
from psycopg2.extras import RealDictCursor, execute_values

# Endereço do banco: vem da variável AIVEN_DB_URL configurada no Render.
DB_URL = os.environ.get("AIVEN_DB_URL")

# Caminho do CSV: pasta "dados" ao lado deste arquivo.
CSV_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "dados", "fato_violencia.csv"
)

_pool = None


def _get_pool():
    """Cria (uma única vez) um conjunto de conexões reaproveitáveis."""
    global _pool
    if _pool is None:
        if not DB_URL:
            raise RuntimeError("AIVEN_DB_URL não configurada")
        _pool = psycopg2_pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=5,
            dsn=DB_URL,
            sslmode="require",
            cursor_factory=RealDictCursor,  # linhas viram dicionários
            connect_timeout=10,
        )
    return _pool


@contextmanager
def get_connection():
    """Pega uma conexão emprestada e devolve ao sair do bloco 'with'."""
    conn = _get_pool().getconn()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        _get_pool().putconn(conn)


def _ler_csv():
    """Lê o CSV e devolve uma lista de tuplas, uma por linha."""
    linhas = []
    # utf-8-sig remove o "BOM" que o pandas/Excel colocam no começo do arquivo
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as arq:
        for r in csv.DictReader(arq, delimiter=";"):
            linhas.append((
                r["fonte"],
                r["tipo_ocorrencia"],
                r["uf"],
                int(r["ano"]),
                int(r["mes"]),
                r["raca_cor"],
                int(r["qtd"]),
            ))
    return linhas


def _inserir(cur, linhas):
    execute_values(
        cur,
        "INSERT INTO fato_violencia "
        "(fonte, tipo_ocorrencia, uf, ano, mes, raca_cor, qtd) VALUES %s",
        linhas,
    )


def init_db():
    """Cria as tabelas (se não existirem) e carrega o CSV se a tabela estiver vazia."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS fato_violencia (
                        id SERIAL PRIMARY KEY,
                        fonte TEXT NOT NULL,
                        tipo_ocorrencia TEXT NOT NULL,
                        uf CHAR(2) NOT NULL,
                        ano INTEGER NOT NULL,
                        mes INTEGER NOT NULL,
                        raca_cor TEXT NOT NULL,
                        qtd INTEGER NOT NULL
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS visits (
                        id SERIAL PRIMARY KEY,
                        path TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                    );
                    """
                )
                cur.execute("SELECT COUNT(*) AS total FROM fato_violencia;")
                if cur.fetchone()["total"] == 0:
                    _inserir(cur, _ler_csv())
            conn.commit()
    except psycopg2.errors.DuplicateTable:
        pass
    except psycopg2.errors.UniqueViolation as exc:
        if "pg_type" not in str(exc):
            raise


def recarregar_csv():
    """Apaga a tabela e grava o CSV de novo. Devolve quantas linhas entraram."""
    linhas = _ler_csv()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE fato_violencia RESTART IDENTITY;")
            _inserir(cur, linhas)
        conn.commit()
    return len(linhas)
