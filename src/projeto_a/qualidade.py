"""Checagens de qualidade da carga (QUA-01 a QUA-06)."""

from dataclasses import dataclass

from sqlalchemy import Connection

from projeto_a.db import executar_sql


class ChecagemFalhou(Exception):
    """Os dados contrariam uma premissa do projeto."""


@dataclass(frozen=True)
class LinhaRelatorio:
    checagem: str
    chave: str
    valor: int | float | str
    detalhe: str = ""


def checar_familias(conn: Connection, arquivo: str, pct: int) -> LinhaRelatorio:
    """QUA-04, na staging: roda antes de qualquer escrita em `operacoes`."""
    desconhecidos = executar_sql(conn, "035_familias.sql", {"pct": pct}).scalars().all()
    if desconhecidos:
        raise ChecagemFalhou(
            f"{arquivo}: títulos sem família em familia_titulo (sql/001_schema.sql): "
            + "; ".join(desconhecidos)
        )
    return LinhaRelatorio("titulos_desconhecidos", arquivo, 0)
