"""Acesso ao PostgreSQL: conexão, execução do SQL versionado e COPY dos ZIPs."""

import zlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

import psycopg
from psycopg import sql
from sqlalchemy import Connection, CursorResult, Engine, PoolProxiedConnection, create_engine, text

from projeto_a.config import RAIZ, get_database_url

SQL_DIR = RAIZ / "sql"
BLOCO = 1024 * 1024

# Primeira linha dos CSVs de 2026, conferida no portal em 2026-12-21.
CABECALHO_INVESTIDORES = (
    "Codigo do Investidor;Data de Adesao;Estado Civil;Genero;Profissao;Idade;UF do Investidor;"
    "Cidade do Investidor;Pais do Investidor;Situacao da Conta;Operou 12 Meses"
).split(";")
CABECALHO_OPERACOES = (
    "Codigo do Investidor;Data da Operacao;Tipo Titulo;Vencimento do Titulo;Quantidade;"
    "Valor do Titulo;Valor da Operacao;Tipo da Operacao;Canal da Operacao"
).split(";")


class CargaError(Exception):
    """Um arquivo de origem não tem o formato esperado."""


def criar_engine(url: str | None = None) -> Engine:
    return create_engine(url or get_database_url())


def executar_sql(
    conn: Connection, arquivo: str, params: Mapping[str, object] | None = None
) -> CursorResult[Any]:
    """Executa `sql/<arquivo>`. Com parâmetros, o arquivo só pode ter um comando."""
    return conn.execute(text((SQL_DIR / arquivo).read_text(encoding="utf-8")), params)


def _conferir_cabecalho(arquivo: str, primeira_linha: bytes, esperadas: list[str]) -> None:
    try:
        recebidas = primeira_linha.decode("utf-8").rstrip("\r\n").split(";")
    except UnicodeDecodeError as erro:
        raise CargaError(f"{arquivo}: o cabeçalho não está em UTF-8") from erro
    if recebidas == esperadas:
        return
    if not set(recebidas) & set(esperadas):
        # Sem cabeçalho, a primeira linha é de um investidor: não citar o conteúdo (AD-008).
        raise CargaError(f"{arquivo}: a primeira linha não é o cabeçalho esperado")
    faltantes = [c for c in esperadas if c not in recebidas]
    extras = [c for c in recebidas if c not in esperadas]
    posicao = next(
        (i for i, (e, r) in enumerate(zip(esperadas, recebidas, strict=False)) if e != r),
        min(len(esperadas), len(recebidas)),
    )
    esperada, recebida = (
        repr(colunas[posicao]) if posicao < len(colunas) else "o fim da linha"
        for colunas in (esperadas, recebidas)
    )
    raise CargaError(
        f"{arquivo}: cabeçalho inesperado; faltantes: {', '.join(faltantes) or 'nenhuma'}; "
        f"extras: {', '.join(extras) or 'nenhuma'}; primeira divergência na posição "
        f"{posicao + 1}: esperado {esperada}, recebido {recebida}"
    )


def copiar_zip(
    raw_conn: PoolProxiedConnection, caminho_zip: Path, tabela: str, colunas_esperadas: list[str]
) -> int:
    """Envia o único CSV do ZIP para a staging, na transação de `raw_conn`.

    A conexão deve vir de `engine.begin()`: um COPY sozinho não abre a transação do SQLAlchemy,
    e o `rollback()` dele não teria efeito.
    """
    comando = sql.SQL(
        "COPY {} FROM STDIN (FORMAT csv, DELIMITER ';', HEADER true, ENCODING 'UTF8')"
    ).format(sql.Identifier(tabela))
    try:
        with ZipFile(caminho_zip) as pacote:
            csvs = [nome for nome in pacote.namelist() if nome.lower().endswith(".csv")]
            if len(csvs) != 1:
                raise CargaError(
                    f"{caminho_zip.name}: esperado 1 CSV no ZIP, encontrados {len(csvs)}"
                )
            with pacote.open(csvs[0]) as membro, raw_conn.cursor() as cursor:
                primeira_linha = membro.readline()
                _conferir_cabecalho(caminho_zip.name, primeira_linha, colunas_esperadas)
                with cursor.copy(comando) as copia:
                    copia.write(primeira_linha)
                    while bloco := membro.read(BLOCO):
                        copia.write(bloco)
                return cursor.rowcount
    except psycopg.DataError as erro:
        # Só a mensagem primária: o contexto do COPY traz a linha do investidor (AD-008).
        raise CargaError(f"{caminho_zip.name}: {erro.diag.message_primary}") from None
    except (
        BadZipFile,
        zlib.error,
        EOFError,
        RuntimeError,
        OSError,
        UnicodeDecodeError,
    ) as erro:
        # Só o tipo: num ZIP danificado, a mensagem do zipfile pode trazer bytes do CSV (AD-008).
        tipo = type(erro).__name__
        raise CargaError(f"{caminho_zip.name}: ZIP corrompido ou ilegível ({tipo})") from None
