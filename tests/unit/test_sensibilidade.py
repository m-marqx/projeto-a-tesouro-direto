"""Alvos de 3, 6 e 12 meses numa base sintética (OPC-01 a OPC-04)."""

from collections.abc import Callable
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import Pipeline

from projeto_a.cortes import montar_cortes
from projeto_a.modelos import CANDIDATOS, Recencia
from projeto_a.sensibilidade import JANELAS, Janela, comparar_janelas, montar_janelas, rotular
from projeto_a.treino import treinar
from projeto_a.variaveis import FEATURES
from tests.unit.test_treino import METRICAS, criar_base

INICIO = date(2023, 1, 1)
ATUAL, PRIMEIRA = date(2025, 12, 31), date(2026, 5, 31)
CALENDARIOS = pytest.mark.parametrize("corte_teste", [ATUAL, PRIMEIRA], ids=["atual", "primeira"])


def janelas(corte_teste: date = ATUAL) -> dict[int, Janela]:
    return {j.meses: j for j in montar_janelas(corte_teste, INICIO)}


def test_horizontes_da_spec() -> None:
    assert JANELAS == (3, 6, 12)
    assert list(janelas()) == [3, 6, 12]


@pytest.mark.parametrize(
    ("corte_teste", "validacao", "tres_treinos"),
    [
        (ATUAL, date(2025, 6, 30), [date(2023, 12, 31), date(2024, 6, 30), date(2024, 12, 31)]),
        (PRIMEIRA, date(2025, 11, 30), [date(2024, 5, 31), date(2024, 11, 30), date(2025, 5, 31)]),
    ],
    ids=["atual", "primeira"],
)
def test_so_treina_com_alvo_que_termina_ate_a_validacao(
    corte_teste: date, validacao: date, tres_treinos: list[date]
) -> None:
    por_mes = janelas(corte_teste)
    assert {j.validacao.data for j in por_mes.values()} == {validacao}
    assert {k: [c.data for c in j.treinos] for k, j in por_mes.items()} == {
        3: tres_treinos,
        6: tres_treinos,
        12: tres_treinos[:2],
    }


@CALENDARIOS
def test_so_12_meses_sobrepoe_o_alvo_do_teste(corte_teste: date) -> None:
    por_mes = janelas(corte_teste)
    assert {k: j.sobrepoe_teste for k, j in por_mes.items()} == {3: False, 6: False, 12: True}
    assert por_mes[6].validacao.fim_alvo == corte_teste


@CALENDARIOS
def test_alvo_de_12_meses_termina_no_fim_do_alvo_de_teste(corte_teste: date) -> None:
    """É o que faz `exigir_base_atual` cobrir OPC-04 sem outra checagem."""
    teste = montar_cortes(corte_teste, inicio_cobertura=INICIO)[-1]
    assert janelas(corte_teste)[12].validacao.fim_alvo == teste.fim_alvo


CORTE = date(2025, 6, 30)


@pytest.mark.parametrize(
    ("proxima", "alvos"),
    [
        (date(2026, 3, 15), (1, 1, 0)),
        (None, (1, 1, 1)),
        (date(2025, 8, 15), (0, 0, 0)),
        (date(2025, 9, 30), (0, 0, 0)),
        (date(2025, 10, 1), (1, 0, 0)),
        (date(2025, 12, 31), (1, 0, 0)),
        (date(2026, 1, 1), (1, 1, 0)),
        (date(2026, 6, 30), (1, 1, 0)),
    ],
    ids=["mes_9", "nenhuma", "mes_2", "fim_3m", "apos_3m", "fim_6m", "apos_6m", "fim_12m"],
)
def test_alvos_pela_primeira_compra(proxima: date | None, alvos: tuple[int, int, int]) -> None:
    base = pd.DataFrame(
        {"corte": [CORTE] * 2, "papel": "validacao", "codigo_investidor": ["x", "outro"], "alvo": 9}
    )
    # Fora da ordem da base: o alvo precisa seguir o código, e não a posição.
    proximas = pd.DataFrame(
        {
            "corte": [CORTE] * 2,
            "codigo_investidor": ["outro", "x"],
            "proxima_compra": [date(2025, 7, 1), proxima],
        }
    )
    rotuladas = [rotular(base, proximas, j) for j in janelas().values()]
    assert [r["codigo_investidor"].tolist() for r in rotuladas] == [["x", "outro"]] * 3
    assert tuple(r["alvo"].iloc[0] for r in rotuladas) == alvos
    assert [r["alvo"].iloc[1] for r in rotuladas] == [0, 0, 0]


@pytest.fixture(scope="module")
def base() -> pd.DataFrame:
    """Uma linha por investidor e corte, com o número da linha numa das variáveis."""
    base = criar_base()
    return base.assign(dias_desde_adesao=np.arange(len(base), dtype=float))


@pytest.fixture(scope="module")
def proximas(base: pd.DataFrame) -> pd.DataFrame:
    """Compras que dão, em 6 meses, o alvo de `base`: quem volta compra no mês 2 ou no 5."""
    linhas = np.arange(len(base))
    dias = np.where(base["alvo"] == 0, np.where(linhas % 2, 50, 150), 300)
    datas = [
        c + timedelta(days=int(d)) if d < 300 or i % 3 == 0 else None
        for i, (c, d) in enumerate(zip(base["corte"], dias, strict=True))
    ]
    return base[["corte", "codigo_investidor"]].assign(proxima_compra=datas)


@pytest.fixture(scope="module")
def execucao(
    base: pd.DataFrame, proximas: pd.DataFrame
) -> tuple[pd.DataFrame, list[pd.DataFrame], list[object]]:
    """Tabela das janelas, o X de cada `fit` e os calibradores criados."""
    ajustes: list[pd.DataFrame] = []
    calibradores: list[object] = []
    with pytest.MonkeyPatch.context() as sessao:
        for classe in (Recencia, Pipeline):
            original = classe.fit

            def espiao(
                self: object,
                X: pd.DataFrame,
                *args: object,
                _fit: Callable[..., object] = original,
                **kwargs: object,
            ) -> object:
                if "dias_desde_adesao" in X:
                    ajustes.append(X)
                return _fit(self, X, *args, **kwargs)

            sessao.setattr(classe, "fit", espiao)
        sessao.setattr(
            CalibratedClassifierCV, "__init__", lambda self, *a, **k: calibradores.append(self)
        )
        tabela = comparar_janelas(base, proximas, montar_janelas(ATUAL, INICIO))
    return tabela, ajustes, calibradores


def test_tabela_tem_18_linhas_por_janela_e_candidato(execucao: tuple) -> None:
    tabela = execucao[0]
    assert list(tabela) == [
        "janela_meses", "modelo", "cortes_de_treino", "n", "taxa_base", "pr_auc", "roc_auc",
        "brier", "captura_10", "fim_alvo", "sobrepoe_teste",
    ]  # fmt: skip
    assert list(zip(tabela["janela_meses"], tabela["modelo"], strict=True)) == [
        (meses, modelo) for meses in (3, 6, 12) for modelo in CANDIDATOS
    ]
    por_janela = tabela.groupby("janela_meses")[["cortes_de_treino", "fim_alvo", "sobrepoe_teste"]]
    tres = "2023-12-31;2024-06-30;2024-12-31"
    assert por_janela.agg(["nunique", "first"]).to_numpy().tolist() == [
        [1, tres, 1, date(2025, 9, 30), 1, False],
        [1, tres, 1, date(2025, 12, 31), 1, False],
        [1, "2023-12-31;2024-06-30", 1, date(2026, 6, 30), 1, True],
    ]


def test_so_os_treinos_elegiveis_sao_ajustados_e_sem_calibrador(
    base: pd.DataFrame, execucao: tuple
) -> None:
    _, ajustes, calibradores = execucao
    assert calibradores == []
    assert len(ajustes) == 18
    treinos = [date(2023, 12, 31), date(2024, 6, 30), date(2024, 12, 31)]
    for i, X in enumerate(ajustes):
        elegiveis = base[base["corte"].isin(treinos[:2] if i >= 12 else treinos)]
        pd.testing.assert_frame_equal(X, elegiveis[list(FEATURES)])


def test_validacao_e_a_mesma_nas_tres_janelas(
    base: pd.DataFrame, proximas: pd.DataFrame, execucao: tuple
) -> None:
    validacao = base[base["papel"] == "validacao"].reset_index(drop=True)
    alvos = []
    for janela in janelas().values():
        linhas = rotular(base, proximas, janela).query("papel == 'validacao'")
        pd.testing.assert_frame_equal(
            linhas.reset_index(drop=True).drop(columns="alvo"), validacao.drop(columns="alvo")
        )
        alvos.append(linhas["alvo"].to_numpy())
    assert (alvos[0] >= alvos[1]).all() and (alvos[1] >= alvos[2]).all()
    tabela = execucao[0]
    assert set(tabela["n"]) == {len(validacao)}
    taxas = tabela.groupby("janela_meses")["taxa_base"].agg(["min", "max"]).to_numpy().tolist()
    assert taxas == [[a.mean()] * 2 for a in alvos]
    assert taxas[0][0] > taxas[1][0] > taxas[2][0]


def test_seis_meses_reproduz_a_validacao_do_treino(base: pd.DataFrame, execucao: tuple) -> None:
    seis = execucao[0].query("janela_meses == 6").reset_index(drop=True)
    colunas = ["modelo", "cortes_de_treino", "n", "taxa_base", *METRICAS]
    pd.testing.assert_frame_equal(seis[colunas], treinar(base).validacao[colunas])
