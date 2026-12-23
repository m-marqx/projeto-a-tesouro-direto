"""Banco de teste: um schema temporário por sessão no servidor de DATABASE_URL.

Sem DATABASE_URL os testes falham em vez de serem pulados.
"""

import json
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import Connection, Engine, make_url, text

from projeto_a.carga import carregar_investidores, carregar_operacoes, limpar_cadastro
from projeto_a.config import get_database_url
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES, criar_engine, executar_sql
from projeto_a.versoes import versao_etapa
from tests.fixtures.sintetico import Linha, csv_bytes, gravar_zip

Preparar = Callable[..., None]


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


@pytest.fixture
def preparar_carga(engine: Engine, tmp_path: Path) -> Preparar:
    """Deixa no banco uma carga concluída com as linhas dadas (todos os códigos na amostra).

    `metadados` troca campos do registro da carga; None remove o campo.
    """

    def _preparar(
        operacoes: list[Linha] | None = None,
        cadastro: list[Linha] | None = None,
        **metadados: str | None,
    ) -> None:
        ops = csv_bytes(CABECALHO_OPERACOES, operacoes or [])
        cad = csv_bytes(CABECALHO_INVESTIDORES, cadastro or [])
        carregar_operacoes(engine, gravar_zip(tmp_path / "o.zip", {"o.csv": ops}), 100)
        carregar_investidores(engine, gravar_zip(tmp_path / "c.zip", {"c.csv": cad}), 100)
        conteudo = {
            "pct": 100,
            "inicio_cobertura": "2023-01-01",
            "fim_cobertura": "2026-11-30",
            "versao_carga": versao_etapa("carga"),
            **metadados,
        }
        with engine.begin() as conn:
            limpar_cadastro(conn)
            conn.execute(text("DELETE FROM metadados_pipeline"))
            conn.execute(
                text("INSERT INTO metadados_pipeline VALUES ('carga', CAST(:c AS jsonb))"),
                {"c": json.dumps({k: v for k, v in conteudo.items() if v is not None})},
            )

    return _preparar


def linhas_do_corte(
    conn: Connection, tabela: str, corte: date = date(2024, 5, 31)
) -> dict[str, dict[str, object]]:
    """Linhas de uma tabela derivada, por código, sem as colunas da chave."""
    consulta = text(f"SELECT * FROM {tabela} WHERE corte = :corte")
    linhas = [dict(linha) for linha in conn.execute(consulta, {"corte": corte}).mappings()]
    return {
        linha.pop("codigo_investidor"): {c: v for c, v in linha.items() if c != "corte"}
        for linha in linhas
    }
