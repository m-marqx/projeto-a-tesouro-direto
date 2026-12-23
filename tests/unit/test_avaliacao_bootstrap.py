import math

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from projeto_a.avaliacao import calcular_metricas, diferencas, paired_bootstrap, resumir

METRICAS = ["pr_auc", "roc_auc", "brier"]


def test_modelos_com_o_mesmo_escore_tem_diferenca_zero() -> None:
    rng = np.random.default_rng(0)
    y, escore = rng.integers(0, 2, 200), rng.random(200)
    escores = {"recencia": escore, "logistica": escore.copy()}

    boot = paired_bootstrap(y, escores, escores, n_boot=50)
    resultado = diferencas(
        boot, calcular_metricas(y, escores, escores), [("logistica", "recencia")], "logistica"
    )

    assert resultado["metrica"].tolist() == METRICAS
    for coluna in ("diferenca", "ic_inf", "ic_sup"):
        assert resultado[coluna].tolist() == [0, 0, 0]
    assert resultado["ic_exclui_zero"].tolist() == [False] * 3
    assert resultado["n_boot_validos"].tolist() == [50] * 3


def test_escore_perfeito_supera_o_aleatorio() -> None:
    rng = np.random.default_rng(1)
    y = np.repeat([0, 1], 100)
    escores = {"recencia": rng.random(200), "hgb": y.astype(float), "logistica": rng.random(200)}
    pares = [("logistica", "recencia"), ("hgb", "recencia"), ("hgb", "logistica")]

    boot = paired_bootstrap(y, escores, escores, n_boot=100)
    resultado = diferencas(boot, calcular_metricas(y, escores, escores), pares, "hgb")

    nomes = ["logistica - recencia", "hgb - recencia", "hgb - logistica"]
    assert resultado["par"].tolist() == nomes * 3
    assert resultado["metrica"].tolist() == [m for m in METRICAS for _ in pares]
    assert resultado["principal"].tolist() == [False, True, False] * 3
    principal = resultado[resultado["principal"]].set_index("metrica")
    assert principal.loc["pr_auc", "ic_inf"] > 0
    assert principal.loc["pr_auc", "diferenca"] == pytest.approx(
        1 - average_precision_score(y, escores["recencia"])
    )
    # No Brier o modelo melhor tem o valor menor, e o IC fica todo abaixo de zero.
    assert principal.loc["brier", "ic_sup"] < 0
    assert principal["ic_exclui_zero"].tolist() == [True] * 3


def test_reamostragem_de_uma_classe_conta_so_no_brier() -> None:
    y = np.zeros(50, dtype=int)
    y[7] = 1
    escores = {"recencia": np.linspace(0, 1, 50)}

    boot = paired_bootstrap(y, escores, escores, n_boot=200)
    resumo = resumir(boot, calcular_metricas(y, escores, escores)).set_index("metrica")

    # Os mesmos sorteios, refeitos aqui: sem a posição 7 não há positivo.
    rng = np.random.default_rng(42)
    com_positivo = sum(7 in rng.integers(0, 50, 50) for _ in range(200))
    assert 0 < com_positivo < 200
    assert resumo["n_boot_validos"].to_dict() == {
        "pr_auc": com_positivo,
        "roc_auc": com_positivo,
        "brier": 200,
    }
    assert resumo[["ic_inf", "ic_sup"]].notna().all(axis=None)


@pytest.mark.parametrize("classe", [0, 1])
def test_amostra_de_uma_classe_so_tem_brier(classe: int) -> None:
    escores = {"recencia": np.linspace(0, 1, 5)}
    valores = calcular_metricas(np.full(5, classe), escores, escores)
    assert {metrica: math.isnan(valor) for (_, metrica), valor in valores.items()} == {
        "pr_auc": True,
        "roc_auc": True,
        "brier": False,
    }


def test_resumo_traz_o_valor_da_amostra_e_os_percentis() -> None:
    rng = np.random.default_rng(2)
    y, dias, prob = rng.integers(0, 2, 80), rng.integers(1, 365, 80), rng.random(80)

    pontual = calcular_metricas(y, {"recencia": dias}, {"recencia": prob})
    assert pontual == {
        ("recencia", "pr_auc"): average_precision_score(y, dias),
        ("recencia", "roc_auc"): roc_auc_score(y, dias),
        ("recencia", "brier"): brier_score_loss(y, prob),
    }

    boot = pd.DataFrame(
        {"reamostragem": range(102), "modelo": "m", "metrica": "pr_auc"}
        | {"valor": [math.nan, *(i / 100 for i in range(101))]}
    )
    linha = resumir(boot, {("m", "pr_auc"): 0.7}).iloc[0].to_dict()
    assert linha == {
        "modelo": "m",
        "metrica": "pr_auc",
        "valor": 0.7,
        "ic_inf": pytest.approx(0.025),
        "ic_sup": pytest.approx(0.975),
        "n_boot_validos": 101,
    }


def test_mesma_semente_repete_e_outra_semente_muda() -> None:
    rng = np.random.default_rng(3)
    y, escores = rng.integers(0, 2, 60), {"recencia": rng.random(60)}

    padrao = paired_bootstrap(y, escores, escores)
    assert padrao["reamostragem"].nunique() == 1000
    curto = paired_bootstrap(y, escores, escores, n_boot=20, seed=42)
    pd.testing.assert_frame_equal(padrao.head(len(curto)), curto)
    assert not paired_bootstrap(y, escores, escores, n_boot=20, seed=43).equals(curto)
