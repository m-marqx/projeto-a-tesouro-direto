"""Schema mensal: variáveis, carga, cobertura e publicação (OPC-05 a OPC-07).

O schema do experimento tem o cenário volumoso, carregado uma vez para o módulo. O mensal é novo
em cada teste.
"""

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from psycopg.errors import RaiseException
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from projeto_a import mensal
from projeto_a.carga import carregar_investidores, carregar_operacoes, limpar_cadastro
from projeto_a.config import DATASET_CADASTRO
from projeto_a.cortes import CORTE_TESTE, Corte
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES, executar_sql
from projeto_a.download import ler_manifest, nome_arquivo
from projeto_a.mensal import corte_mensal, criar_procedimento, gravar_corte
from projeto_a.variaveis import FEATURES, ler_base
from tests.fixtures.sintetico import (
    Linha,
    cenario_vazamento,
    csv_bytes,
    empresa,
    gravar_zip,
    investidor,
    operacao,
)
from tests.integration.conftest import resumo_do_schema

pytestmark = pytest.mark.integration

NO_CORTE_DE_TESTE = date(2026, 1, 10)
CHAMADA = text("CALL recalcular_variaveis()")


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


def carregar_arquivos(engine: Engine, raw_dir: Path) -> None:
    with engine.begin() as conn:
        executar_sql(conn, "001_schema.sql")
    for item in ler_manifest(raw_dir / "manifest.json"):
        carregar = carregar_investidores if item.dataset == DATASET_CADASTRO else carregar_operacoes
        carregar(engine, raw_dir / nome_arquivo(item.url), 10)
    with engine.begin() as conn:
        limpar_cadastro(conn)


def carregar_linhas(
    engine: Engine, pasta: Path, operacoes: list[Linha], cadastro: list[Linha]
) -> None:
    """Um arquivo de cada base, com todos os códigos na amostra."""
    ops = csv_bytes(CABECALHO_OPERACOES, operacoes)
    cad = csv_bytes(CABECALHO_INVESTIDORES, cadastro)
    with engine.begin() as conn:
        executar_sql(conn, "001_schema.sql")
    carregar_operacoes(engine, gravar_zip(pasta / "o.zip", {"o.csv": ops}), 100)
    carregar_investidores(engine, gravar_zip(pasta / "c.zip", {"c.csv": cad}), 100)
    with engine.begin() as conn:
        limpar_cadastro(conn)


def carregar_vazamento(engine: Engine, pasta: Path, corte: Corte) -> None:
    """Operações e adesões até o corte e já no dia seguinte a ele."""
    carregar_linhas(engine, pasta, *cenario_vazamento([(corte.data, corte.fim_alvo)]))


def recalcular(engine: Engine, corte: Corte) -> pd.DataFrame:
    """`base_modelo` mensal depois de gravar o corte e criar e chamar o procedimento."""
    with engine.connect() as conn:
        gravar_corte(conn, corte)
        criar_procedimento(conn)
        conn.execute(CHAMADA)
        conn.commit()
        return ler_base(conn, ["teste"])


def relacoes_publicas(engine: Engine) -> list[tuple]:
    """Sem ler as linhas, que podem ser milhões: uma escrita em massa troca o relfilenode."""
    with engine.connect() as conn:
        return conn.execute(
            text(
                "SELECT relname, relkind::text, relfilenode FROM pg_class"
                " WHERE relnamespace = 'public'::regnamespace ORDER BY 1"
            )
        ).all()


# T6: variáveis


def test_paridade_com_a_base_do_experimento_e_historico_intacto(
    engine: Engine, pronto: Path, engine_mensal: Engine
) -> None:
    publicas, historico = relacoes_publicas(engine), resumo_do_schema(engine)
    assert historico["base_modelo"][0] > 1000
    carregar_arquivos(engine_mensal, pronto / "raw")
    base = recalcular(engine_mensal, corte_mensal(NO_CORTE_DE_TESTE, 12))

    with engine.connect() as conn:
        esperada = ler_base(conn, ["teste"])
    assert set(esperada["corte"]) == {CORTE_TESTE}
    colunas = ["corte", "papel", "codigo_investidor", *FEATURES]
    pd.testing.assert_frame_equal(base[colunas], esperada[colunas], check_exact=True)
    assert base["alvo"].isna().all()
    assert esperada["alvo"].notna().all()

    assert relacoes_publicas(engine) == publicas
    assert resumo_do_schema(engine) == historico
    # A auditoria não é usada aqui, então nem é calculada.
    assert "auditoria_cortes" in historico
    assert "auditoria_cortes" not in resumo_do_schema(engine_mensal)


def test_populacao_sao_as_pessoas_fisicas_com_compra_nos_12_meses(
    engine_mensal: Engine, tmp_path: Path
) -> None:
    """Corte de 2026-11-30: o histórico é (2025-11-30, 2026-11-30]."""
    operacoes = [
        operacao("antes", "30/11/2025"),
        operacao("primeiro_dia", "01/12/2025"),
        operacao("no_corte", "30/11/2026"),
        operacao("depois", "01/12/2026"),
        operacao("so_vendeu", "15/06/2026", tipo="V"),
        operacao("empresa", "15/06/2026"),
        operacao("sem_cadastro", "15/06/2026"),
    ]
    pessoas = [op[0] for op in operacoes if op[0] not in ("empresa", "sem_cadastro")]
    cadastro = [*(investidor(codigo) for codigo in pessoas), empresa("empresa")]
    carregar_linhas(engine_mensal, tmp_path, operacoes, cadastro)
    base = recalcular(engine_mensal, corte_mensal(date(2026, 12, 23), 12))
    assert base["codigo_investidor"].tolist() == ["no_corte", "primeiro_dia"]
    assert set(base["corte"]) == {date(2026, 11, 30)}


def test_o_que_vem_depois_do_corte_nao_muda_nenhuma_linha(
    engine_mensal: Engine, tmp_path: Path
) -> None:
    corte = corte_mensal(date(2026, 12, 23), 12)
    carregar_vazamento(engine_mensal, tmp_path, corte)
    completa = recalcular(engine_mensal, corte)
    assert set(completa["codigo_investidor"]) == {"ativo", "vendedor", "novo0", "parou"}

    with engine_mensal.begin() as conn:
        for tabela, coluna in (("operacoes", "data_operacao"), ("investidores", "data_adesao")):
            apagadas = conn.execute(
                text(f"DELETE FROM {tabela} WHERE {coluna} > :corte"), {"corte": corte.data}
            ).rowcount
            assert apagadas > 0
    pd.testing.assert_frame_equal(recalcular(engine_mensal, corte), completa, check_exact=True)


def test_repetir_a_chamada_de_qualquer_conexao_da_o_mesmo_resultado(
    engine: Engine, engine_mensal: Engine, tmp_path: Path
) -> None:
    corte = corte_mensal(date(2026, 12, 23), 12)
    carregar_vazamento(engine_mensal, tmp_path, corte)
    recalcular(engine_mensal, corte)
    primeira = resumo_do_schema(engine_mensal)
    historico = resumo_do_schema(engine)

    with engine_mensal.connect() as conn:
        for _ in range(3):
            conn.execute(CHAMADA)
        conn.commit()
    assert resumo_do_schema(engine_mensal) == primeira

    # O pg_cron chama assim: nome qualificado e o search_path padrão do banco.
    with engine.begin() as conn:
        conn.execute(text(f"CALL {mensal.SCHEMA}.recalcular_variaveis()"))
    assert resumo_do_schema(engine_mensal) == primeira
    assert resumo_do_schema(engine) == historico


def test_trava_de_outra_conexao_recusa_e_a_propria_passa(
    engine_mensal: Engine, tmp_path: Path
) -> None:
    corte = corte_mensal(date(2026, 12, 23), 12)
    carregar_vazamento(engine_mensal, tmp_path, corte)
    recalcular(engine_mensal, corte)
    antes = resumo_do_schema(engine_mensal)
    travar = text("SELECT pg_try_advisory_lock(hashtext(current_schema()))")

    with engine_mensal.connect() as dona, engine_mensal.connect() as outra:
        assert dona.scalar(travar)
        with pytest.raises(DBAPIError, match="atualizar em curso") as erro:
            outra.execute(CHAMADA)
        assert isinstance(erro.value.orig, RaiseException)
        outra.rollback()
        assert resumo_do_schema(engine_mensal) == antes
        dona.execute(CHAMADA)
        dona.commit()
        dona.execute(text("SELECT pg_advisory_unlock_all()"))
        outra.execute(CHAMADA)


def test_schema_dos_testes_nao_e_o_real(engine_mensal: Engine) -> None:
    assert mensal.SCHEMA.startswith("teste_mensal_")
    with engine_mensal.connect() as conn:
        assert conn.scalar(text("SHOW search_path")) == mensal.SCHEMA
