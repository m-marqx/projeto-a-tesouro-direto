"""Acesso ao PostgreSQL: conexão e execução do SQL versionado."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, CursorResult, Engine, create_engine, text

from projeto_a.config import RAIZ, get_database_url

SQL_DIR = RAIZ / "sql"

# Primeira linha dos CSVs de 2026, conferida no portal em 2026-12-21.
CABECALHO_INVESTIDORES = (
    "Codigo do Investidor;Data de Adesao;Estado Civil;Genero;Profissao;Idade;UF do Investidor;"
    "Cidade do Investidor;Pais do Investidor;Situacao da Conta;Operou 12 Meses"
).split(";")
CABECALHO_OPERACOES = (
    "Codigo do Investidor;Data da Operacao;Tipo Titulo;Vencimento do Titulo;Quantidade;"
    "Valor do Titulo;Valor da Operacao;Tipo da Operacao;Canal da Operacao"
).split(";")


def criar_engine(url: str | None = None) -> Engine:
    return create_engine(url or get_database_url())


def executar_sql(
    conn: Connection, arquivo: str, params: Mapping[str, object] | None = None
) -> CursorResult[Any]:
    """Executa `sql/<arquivo>`. Com parâmetros, o arquivo só pode ter um comando."""
    return conn.execute(text((SQL_DIR / arquivo).read_text(encoding="utf-8")), params)
