"""Banco de teste: um schema temporário por sessão no servidor de DATABASE_URL.

Sem DATABASE_URL os testes falham em vez de serem pulados.
"""

import csv
import json
import shutil
from collections.abc import Callable, Iterator
from datetime import date
from functools import partial
from pathlib import Path
from uuid import uuid4

import pytest
from sklearn.inspection import permutation_importance
from sqlalchemy import Connection, Engine, make_url, text

from projeto_a import avaliacao_teste, config, mensal
from projeto_a.__main__ import main
from projeto_a.avaliacao import paired_bootstrap
from projeto_a.carga import carregar_investidores, carregar_operacoes, limpar_cadastro
from projeto_a.config import get_database_url
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES, criar_engine, executar_sql
from projeto_a.versoes import versao_etapa
from tests.fixtures.sintetico import (
    Linha,
    cenario_volumoso,
    csv_bytes,
    gravar_lote,
    gravar_zip,
)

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
def engine_mensal(engine: Engine) -> Iterator[Engine]:
    """Schema mensal temporário e vazio, apagado no fim do teste."""
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {mensal.SCHEMA}"))
    mensal_ = mensal.criar_engine_mensal()
    try:
        yield mensal_
    finally:
        mensal_.dispose()
        with engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {mensal.SCHEMA} CASCADE"))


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
    conn: Connection, tabela: str, corte: date = date(2023, 12, 31)
) -> dict[str, dict[str, object]]:
    """Linhas de uma tabela derivada, por código, sem as colunas da chave."""
    consulta = text(f"SELECT * FROM {tabela} WHERE corte = :corte")
    linhas = [dict(linha) for linha in conn.execute(consulta, {"corte": corte}).mappings()]
    return {
        linha.pop("codigo_investidor"): {c: v for c, v in linha.items() if c != "corte"}
        for linha in linhas
    }


@pytest.fixture(scope="module")
def pronto(engine: Engine, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Pasta com o lote bruto e as saídas do primeiro `treinar`, com a base no banco.

    O cenário volumoso é carregado uma vez por módulo: quem usa precisa trocar `banco_limpo` por
    uma fixture vazia e devolver o banco como estava.
    """
    pasta = tmp_path_factory.mktemp("volumoso")
    gravar_lote(pasta / "raw", *cenario_volumoso())
    with pytest.MonkeyPatch.context() as sessao:
        apontar(sessao, pasta)
        assert main(["carregar"]) == 0
        assert main(["variaveis"]) == 0
        (pasta / "reports/qualidade_carga.csv").unlink()
        assert main(["treinar"]) == 0
    return pasta


def apontar(ambiente: pytest.MonkeyPatch, pasta: Path) -> None:
    for nome, sub in (("RAW_DIR", "raw"), ("REPORTS_DIR", "reports"), ("MODELS_DIR", "models")):
        ambiente.setattr(config, nome, pasta / sub)


@pytest.fixture
def saida(pronto: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Cópia das saídas prontas, que o teste pode refazer ou estragar."""
    for sub in ("reports", "models"):
        shutil.copytree(pronto / sub, tmp_path / sub)
    apontar(monkeypatch, tmp_path)
    return tmp_path


def encurtar(ambiente: pytest.MonkeyPatch) -> None:
    """20 reamostragens em vez de 1.000 e uma permutação em vez de 5.

    O padrão do bootstrap entra no contexto e não muda.
    """
    ambiente.setattr(avaliacao_teste, "paired_bootstrap", partial(paired_bootstrap, n_boot=20))
    ambiente.setattr(
        avaliacao_teste,
        "permutation_importance",
        lambda *args, **kwargs: permutation_importance(*args, **{**kwargs, "n_repeats": 1}),
    )


@pytest.fixture(scope="module")
def avaliado(pronto: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Saídas prontas mais uma primeira avaliação concluída."""
    pasta = tmp_path_factory.mktemp("avaliado")
    for sub in ("reports", "models"):
        shutil.copytree(pronto / sub, pasta / sub)
    with pytest.MonkeyPatch.context() as sessao:
        apontar(sessao, pasta)
        encurtar(sessao)
        assert main(["avaliar-teste"]) == 0
    return pasta


@pytest.fixture
def saida_avaliada(avaliado: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for sub in ("reports", "models"):
        shutil.copytree(avaliado / sub, tmp_path / sub)
    apontar(monkeypatch, tmp_path)
    return tmp_path


@pytest.fixture
def metadados(engine: Engine) -> Iterator[dict[str, dict]]:
    """Metadados do banco, repostos no fim do teste."""
    with engine.connect() as conn:
        originais = dict(conn.execute(text("TABLE metadados_pipeline")).all())
    yield originais
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM metadados_pipeline"))
        conn.execute(
            text("INSERT INTO metadados_pipeline VALUES (:etapa, CAST(:conteudo AS jsonb))"),
            [{"etapa": e, "conteudo": json.dumps(c)} for e, c in originais.items()],
        )


def resumo_do_schema(engine: Engine) -> dict[str, tuple[int, str]]:
    """Contagem e md5 do conteúdo de cada tabela do schema de `engine`."""
    with engine.connect() as conn:
        tabelas = conn.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")
        ).all()
        return {
            tabela: tuple(
                conn.execute(
                    text(
                        "SELECT count(*), coalesce(md5(string_agg(t::text, '|' ORDER BY t::text)),"
                        f" '') FROM {tabela} AS t"
                    )
                ).one()
            )
            for tabela in tabelas
        }


def foto(pasta: Path) -> dict[str, bytes]:
    return {
        arquivo.relative_to(pasta).as_posix(): arquivo.read_bytes()
        for sub in ("models", "reports")
        for arquivo in (pasta / sub).glob("*")
    }


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def manifesto(pasta: Path) -> dict:
    return json.loads((pasta / "models/manifest_modelos.json").read_text(encoding="utf-8"))
