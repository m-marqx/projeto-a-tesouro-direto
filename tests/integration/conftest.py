"""Banco de teste: um schema temporário por sessão no servidor de DATABASE_URL.

Sem DATABASE_URL os testes falham em vez de serem pulados.
"""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from sqlalchemy import Connection, Engine, make_url, text

from projeto_a.config import get_database_url
from projeto_a.db import criar_engine, executar_sql


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url_real = get_database_url()
    schema = f"teste_{uuid4().hex}"
    # O search_path vai na própria URL, então a CLI também enxerga só o schema temporário.
    url = make_url(url_real).update_query_dict({"options": f"-csearch_path={schema}"})
    administrador = criar_engine(url_real)
    with administrador.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    try:
        with pytest.MonkeyPatch.context() as ambiente:
            ambiente.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
            engine = criar_engine()
            yield engine
            engine.dispose()
    finally:
        with administrador.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        administrador.dispose()


@pytest.fixture(autouse=True)
def banco_limpo(engine: Engine) -> None:
    with engine.begin() as conn:
        executar_sql(conn, "001_schema.sql")
        tabelas = conn.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")
        ).all()
        conn.execute(text(f"TRUNCATE {', '.join(tabelas)}"))


@pytest.fixture
def conn(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conexao:
        yield conexao
