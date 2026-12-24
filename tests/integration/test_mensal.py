"""Schema mensal: variáveis, carga, cobertura e publicação (OPC-05 a OPC-07).

O schema do experimento tem o cenário volumoso, carregado uma vez para o módulo. O mensal é novo
em cada teste.
"""

import math
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from psycopg.errors import RaiseException
from sqlalchemy import Engine, event, text
from sqlalchemy.exc import DBAPIError

from projeto_a import carga, mensal
from projeto_a.carga import carregar_investidores, carregar_operacoes, limpar_cadastro
from projeto_a.config import DATASET_OPERACOES
from projeto_a.cortes import CORTE_TESTE, CoberturaInsuficiente, Corte, fim_do_mes
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES, CargaError, executar_sql
from projeto_a.download import ler_manifest
from projeto_a.mensal import (
    carregar_lote,
    conferir_cobertura,
    corte_mensal,
    criar_procedimento,
    gravar_corte,
    lote_vigente,
    publicar_lote,
    validar_lote_mensal,
)
from projeto_a.variaveis import FEATURES, ler_base
from tests.fixtures.sintetico import (
    Linha,
    Lote,
    ate_janeiro_de_2027,
    cadastro_padrao,
    cenario_vazamento,
    csv_bytes,
    empresa,
    gravar_lote,
    gravar_zip,
    investidor,
    operacao,
    operacoes_padrao,
)
from tests.integration.conftest import resumo_do_schema

pytestmark = pytest.mark.integration

NO_CORTE_DE_TESTE = date(2026, 1, 10)
CHAMADA = text("CALL recalcular_variaveis()")


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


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
    carregar_lote(engine_mensal, pronto / "raw", ler_manifest(pronto / "raw/manifest.json"), 10)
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
    # A tabela também, e não só a base: o RFV repete o filtro e esconderia um erro nela.
    with engine_mensal.connect() as conn:
        populacao = conn.scalars(text("SELECT codigo_investidor FROM populacao ORDER BY 1")).all()
    assert populacao == ["no_corte", "primeiro_dia"]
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


# T7: carga e cobertura

ANOS_2027 = (2023, 2024, 2025, 2026, 2027)
CORTE_DE_JANEIRO = corte_mensal(date(2027, 2, 10), 12)


def lote_2027() -> tuple[Lote, Lote]:
    return ate_janeiro_de_2027(operacoes_padrao(), cadastro_padrao())


def carregar_mensal(engine: Engine, raw_dir: Path, anos: tuple[int, ...] = ANOS_2027) -> None:
    carregar_lote(engine, raw_dir, validar_lote_mensal(raw_dir, anos), 10)


def test_lote_com_2027_so_passa_com_o_arquivo_e_os_anos_voltam(tmp_path: Path) -> None:
    operacoes, cadastro = lote_2027()
    itens = gravar_lote(tmp_path / "completo", operacoes, cadastro)
    manifesto = validar_lote_mensal(tmp_path / "completo", ANOS_2027)
    assert sorted(manifesto, key=str) == sorted(itens, key=str)
    assert {i.nome[-4:] for i in manifesto if i.dataset == DATASET_OPERACOES} == {
        "2023", "2024", "2025", "2026", "2027",
    }  # fmt: skip
    assert carga.ANOS_OPERACOES == (2023, 2024, 2025, 2026)

    del operacoes["2027"]
    gravar_lote(tmp_path / "sem_2027", operacoes, cadastro)
    with pytest.raises(CargaError, match="faltam: de 2027"):
        validar_lote_mensal(tmp_path / "sem_2027", ANOS_2027)
    assert carga.ANOS_OPERACOES == (2023, 2024, 2025, 2026)


def test_virada_do_ano_com_corte_num_domingo(
    engine: Engine,
    pronto: Path,
    engine_mensal: Engine,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """31/01/2027 é domingo, e a última operação é de sexta, 29/01."""
    historico = resumo_do_schema(engine)
    assert historico["operacoes"][0] > 1000
    gravar_lote(tmp_path, *lote_2027())
    carregar_mensal(engine_mensal, tmp_path)
    with engine_mensal.connect() as conn:
        conferir_cobertura(conn, CORTE_DE_JANEIRO)
        assert conn.scalar(text("SELECT max(data_operacao) FROM operacoes")) == date(2027, 1, 29)
    assert [r for r in caplog.records if r.levelname == "WARNING"] == []
    assert recalcular(engine_mensal, CORTE_DE_JANEIRO)["codigo_investidor"].nunique() == 120
    assert resumo_do_schema(engine) == historico


def test_zip_renomeado_troca_a_origem_sem_sobras(engine_mensal: Engine, tmp_path: Path) -> None:
    antigo, novo = "operacoestesourodireto2025.zip", "operacoes2025v2.zip"
    lote = lote_2027()
    gravar_lote(tmp_path / "a", *lote)
    carregar_mensal(engine_mensal, tmp_path / "a")
    consulta = text(
        "SELECT arquivo_origem, count(*) FROM operacoes GROUP BY 1 ORDER BY arquivo_origem"
    )
    with engine_mensal.connect() as conn:
        antes = dict(conn.execute(consulta).all())
    assert antes[antigo] == 120

    gravar_lote(tmp_path / "b", *lote, renomear={antigo: novo})
    carregar_mensal(engine_mensal, tmp_path / "b")
    with engine_mensal.connect() as conn:
        depois = dict(conn.execute(consulta).all())
    assert depois == {novo if nome == antigo else nome: n for nome, n in antes.items()}


def test_ano_sem_operacao_valida_e_erro(engine_mensal: Engine, tmp_path: Path) -> None:
    operacoes, cadastro = lote_2027()
    operacoes["2027"] = [operacao(data="31/02/2027"), operacao("6")]
    gravar_lote(tmp_path, operacoes, cadastro)
    with pytest.raises(CargaError, match="2027.zip: nenhuma operação válida"):
        carregar_mensal(engine_mensal, tmp_path)


def operar(engine: Engine, pasta: Path, *dias: date) -> None:
    carregar_linhas(engine, pasta, [operacao("a", f"{dia:%d/%m/%Y}") for dia in dias], [])


def fins_de_mes(corte: Corte, *sem: date) -> list[date]:
    """O último dia de cada um dos 12 meses até o corte, menos os meses de `sem`."""
    dias = [fim_do_mes(corte.data, -i) for i in range(12)]
    return [dia for dia in dias if dia.replace(day=1) not in sem]


@pytest.mark.parametrize(("dias", "aceita"), [(0, True), (4, True), (5, False)])
def test_ultima_operacao_ate_4_dias_antes_do_corte(
    engine_mensal: Engine, tmp_path: Path, dias: int, aceita: bool
) -> None:
    ultima = CORTE_DE_JANEIRO.data - timedelta(days=dias)
    operar(engine_mensal, tmp_path, *fins_de_mes(CORTE_DE_JANEIRO)[1:], ultima)
    with engine_mensal.connect() as conn:
        if aceita:
            conferir_cobertura(conn, CORTE_DE_JANEIRO)
            return
        with pytest.raises(CoberturaInsuficiente) as erro:
            conferir_cobertura(conn, CORTE_DE_JANEIRO)
    assert "2027-01-26" in str(erro.value)
    assert "2027-01-31" in str(erro.value)


def test_sem_nenhuma_operacao_e_cobertura_insuficiente(engine_mensal: Engine) -> None:
    with engine_mensal.begin() as conn:
        executar_sql(conn, "001_schema.sql")
        with pytest.raises(CoberturaInsuficiente, match="nenhuma data"):
            conferir_cobertura(conn, CORTE_DE_JANEIRO)


@pytest.mark.parametrize("mes", [date(2026, 2, 1), date(2026, 9, 1)], ids=["primeiro", "meio"])
def test_mes_vazio_no_historico_e_recusado(
    engine_mensal: Engine, tmp_path: Path, mes: date
) -> None:
    operar(engine_mensal, tmp_path, *fins_de_mes(CORTE_DE_JANEIRO, mes))
    with engine_mensal.connect() as conn, pytest.raises(CoberturaInsuficiente) as erro:
        conferir_cobertura(conn, CORTE_DE_JANEIRO)
    assert f"Nenhuma operação em {mes:%Y-%m}," in str(erro.value)


def test_cobertura_vale_para_todo_o_historico_do_modelo(
    engine_mensal: Engine, tmp_path: Path
) -> None:
    """Com m = 17, um mês vazio há 15 meses para; com m = 12, ele já está fora."""
    fim = date(2026, 5, 31)
    operar(engine_mensal, tmp_path, *(fim_do_mes(fim, -i) for i in range(17) if i != 15))
    hoje = date(2026, 6, 10)
    with engine_mensal.connect() as conn:
        conferir_cobertura(conn, corte_mensal(hoje, 12))
        with pytest.raises(CoberturaInsuficiente, match="Nenhuma operação em 2025-02,"):
            conferir_cobertura(conn, corte_mensal(hoje, 17))


@pytest.mark.parametrize(
    ("hoje", "avisos"),
    [(date(2027, 7, 10), 1), (date(2027, 8, 10), 0)],
    ids=["corte_2027-06-30", "corte_2027-07-31"],
)
def test_julho_de_2026_so_avisa_enquanto_esta_no_historico(
    engine_mensal: Engine,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    hoje: date,
    avisos: int,
) -> None:
    corte = corte_mensal(hoje, 12)
    operar(engine_mensal, tmp_path, *fins_de_mes(corte, date(2026, 7, 1)))
    with engine_mensal.connect() as conn:
        conferir_cobertura(conn, corte)
    mensagens = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(mensagens) == avisos
    assert all("2026-07" in m for m in mensagens)


# T9: publicação

LOTE_A = {"dados": [["operacoes", "id", "a" * 64]], "corte": "2026-11-30", "impressao": "f" * 64}
LOTE_B = LOTE_A | {"dados": [["operacoes", "id", "b" * 64]]}


def montar_risco(*probabilidades: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "codigo_investidor": [f"c{i}" for i in range(len(probabilidades))],
            "corte": date(2026, 11, 30),
            "probabilidade": probabilidades,
            "decil": [i % 10 + 1 for i in range(len(probabilidades))],
        }
    )


RISCO_A = montar_risco(0.1, 1 / 3, 0.9)
RISCO_B = montar_risco(0.2, 0.4, 0.6, 0.8)


def publicar(engine: Engine, risco: pd.DataFrame, lote: dict) -> None:
    with engine.connect() as conn:
        publicar_lote(conn, risco, lote)


def vigente(engine: Engine, lote: dict) -> bool:
    with engine.connect() as conn:
        return lote_vigente(conn, lote)


def probabilidades(engine: Engine) -> list[float]:
    with engine.connect() as conn:
        return list(
            conn.scalars(text("SELECT probabilidade FROM risco_atual ORDER BY codigo_investidor"))
        )


def test_publicar_grava_as_linhas_exatas_e_torna_o_lote_vigente(engine_mensal: Engine) -> None:
    assert not vigente(engine_mensal, LOTE_A)  # sem as tabelas
    publicar(engine_mensal, RISCO_A, LOTE_A)
    with engine_mensal.connect() as conn:
        linhas = conn.execute(text("TABLE risco_atual ORDER BY codigo_investidor")).all()
        n = conn.scalar(text("SELECT n FROM ultimo_lote_aplicado"))
    assert [tuple(linha) for linha in linhas] == [
        ("c0", date(2026, 11, 30), 0.1, 1, "f" * 64),
        ("c1", date(2026, 11, 30), 1 / 3, 2, "f" * 64),
        ("c2", date(2026, 11, 30), 0.9, 3, "f" * 64),
    ]
    assert n == 3
    assert vigente(engine_mensal, LOTE_A)
    assert not vigente(engine_mensal, LOTE_B)


@pytest.mark.parametrize(
    "mudar",
    [
        "DROP TABLE risco_atual",
        "DROP TABLE ultimo_lote_aplicado",
        "DELETE FROM ultimo_lote_aplicado",
        "DELETE FROM risco_atual WHERE codigo_investidor = 'c0'",
        "DELETE FROM risco_atual",
    ],
)
def test_lote_deixa_de_ser_vigente_se_as_tabelas_mudam(engine_mensal: Engine, mudar: str) -> None:
    publicar(engine_mensal, RISCO_A, LOTE_A)
    assert vigente(engine_mensal, LOTE_A)
    with engine_mensal.begin() as conn:
        conn.execute(text(mudar))
    assert not vigente(engine_mensal, LOTE_A)


def test_probabilidade_alterada_na_ultima_casa_e_percebida(engine_mensal: Engine) -> None:
    publicar(engine_mensal, RISCO_A, LOTE_A)
    with engine_mensal.begin() as conn:
        conn.execute(
            text("UPDATE risco_atual SET probabilidade = :p WHERE codigo_investidor = 'c1'"),
            {"p": math.nextafter(1 / 3, 1)},
        )
    assert probabilidades(engine_mensal)[1] == math.nextafter(1 / 3, 1)
    assert not vigente(engine_mensal, LOTE_A)


def test_falha_entre_as_duas_escritas_preserva_o_lote_anterior(engine_mensal: Engine) -> None:
    publicar(engine_mensal, RISCO_A, LOTE_A)
    antes = resumo_do_schema(engine_mensal)
    with engine_mensal.begin() as conn:
        conn.execute(
            text(
                "CREATE FUNCTION recusar() RETURNS trigger LANGUAGE plpgsql AS"
                " $$ BEGIN RAISE EXCEPTION 'falha simulada'; END $$"
            )
        )
        conn.execute(
            text(
                "CREATE TRIGGER t BEFORE INSERT ON ultimo_lote_aplicado"
                " FOR EACH ROW EXECUTE FUNCTION recusar()"
            )
        )
    with pytest.raises(DBAPIError, match="falha simulada"):
        publicar(engine_mensal, RISCO_B, LOTE_B)
    assert resumo_do_schema(engine_mensal) == antes
    assert vigente(engine_mensal, LOTE_A)


def test_leitura_concorrente_ve_o_lote_anterior_inteiro(engine_mensal: Engine) -> None:
    publicar(engine_mensal, RISCO_A, LOTE_A)
    lidos = []

    def ler_antes_da_segunda_escrita(_conn: object, _cursor: object, comando: str, *_: object):  # noqa: ANN202
        if comando.startswith("INSERT INTO ultimo_lote_aplicado"):
            with leitor.connect() as conn:
                conn.execute(text("SET lock_timeout = '2s'"))  # falhar em vez de esperar
                lidos.append(lote_vigente(conn, LOTE_A))
            lidos.append(probabilidades(leitor))

    leitor = mensal.criar_engine_mensal()
    event.listen(engine_mensal, "before_cursor_execute", ler_antes_da_segunda_escrita)
    try:
        publicar(engine_mensal, RISCO_B, LOTE_B)
    finally:
        leitor.dispose()
    assert lidos == [True, [0.1, 1 / 3, 0.9]]
    assert probabilidades(engine_mensal) == [0.2, 0.4, 0.6, 0.8]


def test_nunca_ha_mais_de_um_lote_aplicado(engine_mensal: Engine) -> None:
    for risco, lote in ((RISCO_A, LOTE_A), (RISCO_B, LOTE_B), (RISCO_B, LOTE_B)):
        publicar(engine_mensal, risco, lote)
        with engine_mensal.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM ultimo_lote_aplicado")) == 1
    assert vigente(engine_mensal, LOTE_B)
    # Nem por fora de `publicar_lote`.
    with engine_mensal.connect() as conn, pytest.raises(DBAPIError, match="unico"):
        conn.execute(
            text("INSERT INTO ultimo_lote_aplicado VALUES (false, CAST('{}' AS jsonb), 0, '')")
        )


@pytest.mark.parametrize(
    ("linha", "restricao"),
    [
        ("('novo', '2026-11-30', 1.5, 1, 'f')", "probabilidade"),
        ("('novo', '2026-11-30', -0.1, 1, 'f')", "probabilidade"),
        ("('novo', '2026-11-30', 0.5, 11, 'f')", "decil"),
        ("('novo', '2026-11-30', 0.5, 0, 'f')", "decil"),
        ("('c0', '2026-11-30', 0.5, 1, 'f')", "pkey"),
    ],
)
def test_risco_atual_recusa_valor_impossivel_e_codigo_repetido(
    engine_mensal: Engine, linha: str, restricao: str
) -> None:
    publicar(engine_mensal, RISCO_A, LOTE_A)
    with engine_mensal.connect() as conn, pytest.raises(DBAPIError, match=restricao):
        conn.execute(text(f"INSERT INTO risco_atual VALUES {linha}"))
