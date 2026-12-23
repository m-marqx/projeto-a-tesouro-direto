import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score

from projeto_a.avaliacao import group_audit

METRICAS = ["taxa_base", "prob_media", "diferenca", "pr_auc", "recall_top20", "taxa_selecao_top20"]


def auditar(
    partes: dict[str | None, tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> pd.DataFrame:
    """Audita uma dimensão a partir de (y, prob, selecionado) por grupo, indexada pelo grupo."""
    y, prob, selecionado = (np.concatenate(c) for c in zip(*partes.values(), strict=True))
    grupos = pd.DataFrame(
        {"regiao": [g for g, (alvos, _, _) in partes.items() for _ in alvos]}, dtype=object
    )
    return group_audit(y, prob, prob, selecionado, grupos).set_index("grupo")


def parte(n: int, positivos: int, selecionados: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Positivos primeiro, seleção a partir do início e probabilidade igual à taxa do grupo."""
    posicao = np.arange(n)
    return (posicao < positivos).astype(int), np.full(n, positivos / n), posicao < selecionados


def test_grupo_com_menos_de_100_sai_so_com_o_nome() -> None:
    resultado = auditar({"99": parte(99, 50, 20), "100": parte(100, 50, 20)})
    assert resultado["suprimido"].to_dict() == {"99": True, "100": False}
    assert resultado.loc["99", "dimensao"] == "regiao"
    assert resultado.loc["99"].drop(["dimensao", "suprimido"]).isna().all()
    assert resultado.loc["100"].notna().all()


def test_grupo_com_poucos_positivos_mostra_so_as_contagens() -> None:
    resultado = auditar(
        {
            "15": parte(200, 15, 40),
            "19": parte(200, 19, 40),
            "20": parte(200, 20, 40),
            "so_negativos": parte(200, 0, 40),
        }
    )
    assert resultado["suprimido"].tolist() == [False] * 4
    assert resultado["n"].tolist() == [200] * 4
    assert resultado["positivos"].to_dict() == {"15": 15, "19": 19, "20": 20, "so_negativos": 0}
    vazias = [*METRICAS, "relevante"]
    assert resultado.loc[["15", "19", "so_negativos"], vazias].isna().all(axis=None)
    assert resultado.loc["20", vazias].notna().all()


def test_metricas_do_grupo_e_o_recall_global() -> None:
    # Norte: recall 30/50. Sul: 10/50. Sem região: 60/100, só no global (100/200 = 0,5).
    y, prob, selecionado = parte(200, 50, 30)
    resultado = auditar(
        {
            "Norte": (y, prob + 0.04, selecionado),
            "Sul": parte(100, 50, 10),
            None: parte(150, 100, 60),
        }
    )
    assert resultado.index.tolist() == ["Norte", "Sul"]
    assert resultado.loc["Norte", ["n", "positivos"]].tolist() == [200, 50]
    assert resultado.loc["Norte", METRICAS].tolist() == pytest.approx(
        [0.25, 0.29, 0.04, 0.25, 0.6, 0.15]
    )
    assert resultado["relevante"].tolist() == [True, True]


def test_grupo_com_escore_de_ruido_e_relevante_e_grupo_igual_ao_global_nao() -> None:
    # No grupo bom o escore separa as classes. No ruim é sorteado, com a mesma média.
    rng = np.random.default_rng(0)
    y = np.repeat([1, 0], 1000)
    bom, ruido = np.where(y == 1, 0.8, 0.2), rng.permutation(np.repeat([0.8, 0.2], 1000))
    resultado = auditar({"bom": (y, bom, bom > 0.5), "ruido": (y, ruido, ruido > 0.5)})
    assert resultado["relevante"].to_dict() == {"bom": True, "ruido": True}
    assert resultado.loc["ruido", "diferenca"] == pytest.approx(0, abs=1e-12)
    assert resultado.loc["ruido", "pr_auc"] < 0.6 < resultado.loc["bom", "pr_auc"]

    iguais = auditar({"a": (y, bom, bom > 0.5), "b": (y, bom, bom > 0.5)})
    assert iguais["relevante"].tolist() == [False, False]


@pytest.mark.parametrize(
    ("desvio", "selecionados", "esperado"),
    [(0.06, 50, True), (-0.06, 50, True), (0.04, 50, False), (0, 40, True), (0, 48, False)],
)
def test_relevante_por_calibracao_ou_por_recall(
    desvio: float, selecionados: int, esperado: bool
) -> None:
    # O grupo grande fixa o recall global perto de 0,5.
    y, prob, selecionado = parte(200, 100, selecionados)
    resultado = auditar({"grande": parte(20000, 10000, 5000), "x": (y, prob + desvio, selecionado)})
    assert resultado.loc["x", "relevante"] == esperado


def test_pr_auc_usa_o_ranking_e_cada_coluna_e_uma_dimensao() -> None:
    rng = np.random.default_rng(1)
    y, dias = rng.integers(0, 2, 200), rng.permutation(200)
    grupos = pd.DataFrame(
        {"genero": ["M", "F"] * 100, "regiao": ["Sul"] * 200}, index=range(5, 205)
    )

    resultado = group_audit(y, dias, np.full(200, 0.5), dias > 160, grupos)

    assert resultado[["dimensao", "grupo"]].to_numpy().tolist() == [
        ["genero", "F"],
        ["genero", "M"],
        ["regiao", "Sul"],
    ]
    assert resultado["n"].tolist() == [100, 100, 200]
    assert resultado.loc[2, "pr_auc"] == pytest.approx(average_precision_score(y, dias))
