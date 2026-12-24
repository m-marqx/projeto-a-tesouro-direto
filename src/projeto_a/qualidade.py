"""Checagens de qualidade da carga (QUA-01 a QUA-06)."""

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import Connection

from projeto_a.config import CODIGO_COMPRA, SAL_AMOSTRA
from projeto_a.cortes import CORTES
from projeto_a.db import executar_sql
from projeto_a.privacidade import MIN_GRUPO, suprimir_grupo

MIN_PARES = 100
MIN_FRACAO_COMPRA = 0.90

# Primeiro dia lido por um corte, históricos (exclusive, inclusive] e fim do alvo de teste (AD-004).
INICIO_HISTORICO = min(c.inicio_vencimentos for c in CORTES) + timedelta(days=1)
JANELAS_HISTORICO = [(c.inicio_12m, c.data) for c in CORTES]
FIM_ALVO_TESTE = CORTES[-1].fim_alvo


class ChecagemFalhou(Exception):
    """Os dados contrariam uma premissa do projeto."""


@dataclass(frozen=True)
class LinhaRelatorio:
    """`n_investidores` é o tamanho do grupo quando `valor` é uma métrica dele (AD-008).

    O valor bruto fica aqui; quem suprime é `gravar_relatorio`. Não escrever a linha em log.
    """

    checagem: str
    chave: str
    valor: int | float | str
    detalhe: str = ""
    n_investidores: int | None = None


def checar_familias(conn: Connection, arquivo: str, pct: int) -> LinhaRelatorio:
    """QUA-04, na staging: roda antes de qualquer escrita em `operacoes`."""
    desconhecidos = executar_sql(conn, "035_familias.sql", {"pct": pct}).scalars().all()
    if desconhecidos:
        raise ChecagemFalhou(
            f"{arquivo}: títulos sem família em familia_titulo (sql/001_schema.sql): "
            + "; ".join(desconhecidos)
        )
    return LinhaRelatorio("titulos_desconhecidos", arquivo, 0)


def checar_codigo_compra(conn: Connection) -> LinhaRelatorio:
    """QUA-01: confere nos preços que `CODIGO_COMPRA` é a compra do investidor."""
    pares, mais_cara = executar_sql(conn, "031_codigo_compra.sql", {"compra": CODIGO_COMPRA}).one()
    fracao = mais_cara / pares if pares else 0.0
    if pares < MIN_PARES or fracao < MIN_FRACAO_COMPRA:
        raise ChecagemFalhou(
            f"QUA-01: {CODIGO_COMPRA!r} é o código mais caro em {fracao:.4f} de {pares} pares; "
            f"o mínimo é {MIN_FRACAO_COMPRA} em {MIN_PARES} pares. Rever AD-005."
        )
    return LinhaRelatorio("codigo_compra_mais_caro", CODIGO_COMPRA, fracao, f"{pares} pares")


def checar_cobertura_temporal(conn: Connection, inicio: date, fim_alvo_teste: date) -> date:
    """QUA-02: devolve a última data das operações, que precisa cobrir o alvo de teste.

    Um mês sem operações entre `inicio`, um dia 1º, e o fim do alvo também para a carga: quem só
    comprou nele contaria como abandono.
    """
    fim, vazios = executar_sql(
        conn, "032_cobertura_temporal.sql", {"inicio": inicio, "fim": fim_alvo_teste}
    ).one()
    if fim is None or fim < fim_alvo_teste:
        raise ChecagemFalhou(
            f"QUA-02: as operações vão até {fim or 'nenhuma data'}, antes do fim do alvo de teste "
            f"({fim_alvo_teste}). Recuar os cortes (AD-004)."
        )
    if vazios:
        raise ChecagemFalhou(
            f"QUA-02: nenhuma operação em {', '.join(f'{mes:%Y-%m}' for mes in vazios)}, dentro "
            "das janelas dos cortes. Conferir a fonte ou mudar os cortes (AD-004)."
        )
    return fim


def cobertura_ligacao(
    conn: Connection, janelas: Iterable[tuple[date, date]]
) -> list[LinhaRelatorio]:
    """QUA-03: percentual dos códigos com cadastro, no total e entre os compradores da janela."""
    linhas = []
    for inicio, fim in [(None, None), *janelas]:
        codigos, ligados = executar_sql(
            conn,
            "033_cobertura_ligacao.sql",
            {"inicio": inicio, "fim": fim, "compra": CODIGO_COMPRA},
        ).one()
        linhas.append(
            LinhaRelatorio(
                "cobertura_ligacao_pct",
                f"compradores ({inicio}, {fim}]" if inicio else "total",
                100 * ligados / codigos if codigos else 0.0,
                f"{ligados} de {codigos} códigos",
                n_investidores=codigos,
            )
        )
    return linhas


def fracao_selic_preco_zero(conn: Connection) -> LinhaRelatorio:
    """QUA-05."""
    fracao = executar_sql(conn, "036_selic_preco_zero.sql").scalar_one()
    return LinhaRelatorio(
        "selic_preco_zero", "selic", "sem operações" if fracao is None else fracao
    )


def conferir_carga(conn: Connection, pct: int) -> tuple[list[LinhaRelatorio], date]:
    """Checagens do fim da carga. Devolve as linhas do relatório e o fim da cobertura."""
    codigo_compra = checar_codigo_compra(conn)
    fim_cobertura = checar_cobertura_temporal(conn, INICIO_HISTORICO, FIM_ALVO_TESTE)
    linhas = [
        LinhaRelatorio("amostra", "pct", pct),
        LinhaRelatorio("amostra", "sal", SAL_AMOSTRA),
        codigo_compra,
        LinhaRelatorio("fim_cobertura", "operacoes", str(fim_cobertura)),
        *cobertura_ligacao(conn, JANELAS_HISTORICO),
        fracao_selic_preco_zero(conn),
    ]
    return linhas, fim_cobertura


def gravar_relatorio(linhas: Iterable[LinhaRelatorio], caminho: Path) -> None:
    """Grava o CSV na ordem recebida, sem as métricas de grupos pequenos (AD-008)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    parcial = caminho.with_name(caminho.name + ".part")
    try:
        with parcial.open("w", encoding="utf-8", newline="") as arquivo:
            saida = csv.writer(arquivo, lineterminator="\n")
            saida.writerow(["checagem", "chave", "valor", "detalhe"])
            for linha in linhas:
                valor, detalhe = linha.valor, linha.detalhe
                if linha.n_investidores is not None and suprimir_grupo(linha.n_investidores):
                    valor, detalhe = "suprimido", f"menos de {MIN_GRUPO} investidores"
                elif isinstance(valor, float):
                    valor = round(valor, 4)
                saida.writerow([linha.checagem, linha.chave, valor, detalhe])
        parcial.replace(caminho)
    finally:
        parcial.unlink(missing_ok=True)
