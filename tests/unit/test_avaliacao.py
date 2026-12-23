import math

import numpy as np
import pandas as pd
import pytest

from projeto_a.avaliacao import calibration_table, capture_at_k, needs_recalibration, ordenar


def test_captura_no_caso_conhecido_da_spec() -> None:
    y = np.array([1, 1, 0, 0, 1, 0, 0, 0, 0, 0])
    ranking = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0])

    resultado = capture_at_k(y, ranking, np.arange(10), ks=(0.2,))

    assert len(resultado) == 1
    assert resultado.iloc[0].to_dict() == pytest.approx(
        {
            "k": 0.2,
            "n_contatados": 2,
            "positivos_capturados": 2,
            "captura": 0.6667,
            "precisao": 1.0,
            "lift": 3.3333,
            "teto": 0.6667,
        },
        rel=0,
        abs=5e-5,
    )


def test_empate_na_fronteira_segue_o_bucket_crescente() -> None:
    ranking = np.array([5, 9, 5, 5])
    desempate = np.array([30, 99, 10, 20])
    assert ordenar(ranking, desempate).tolist() == [1, 2, 3, 0]

    # Só o investidor de bucket 10 entra no top 2 junto do maior escore.
    y = np.array([0, 0, 1, 0])
    for ordem in ([0, 1, 2, 3], [3, 2, 1, 0]):
        resultado = capture_at_k(y[ordem], ranking[ordem], desempate[ordem], ks=(0.5,))
        assert resultado["positivos_capturados"].tolist() == [1]


def test_captura_arredonda_para_cima_e_contata_no_maximo_todos() -> None:
    y = np.array([1, 0, 0, 0, 0, 0, 1])
    resultado = capture_at_k(y, np.arange(7), np.zeros(7), ks=(0.2, 1.0))
    assert resultado["n_contatados"].tolist() == [2, 7]
    assert resultado["teto"].tolist() == [1.0, 1.0]
    assert resultado["captura"].tolist() == [0.5, 1.0]


def test_captura_usa_por_padrao_os_quatro_k_da_spec() -> None:
    resultado = capture_at_k(np.array([1, 0] * 50), np.arange(100), np.zeros(100))
    assert resultado["k"].tolist() == [0.05, 0.10, 0.20, 0.30]
    assert resultado["n_contatados"].tolist() == [5, 10, 20, 30]


@pytest.mark.parametrize("k", [0, -0.1, 1.01, math.nan])
def test_captura_recusa_k_fora_do_intervalo(k: float) -> None:
    with pytest.raises(ValueError, match="k deve estar em"):
        capture_at_k(np.array([1, 0]), np.array([1, 0]), np.zeros(2), ks=(k,))


@pytest.mark.parametrize(("n", "tamanhos"), [(1000, [100] * 10), (1005, [101] * 5 + [100] * 5)])
def test_calibracao_divide_em_dez_faixas_iguais(n: int, tamanhos: list[int]) -> None:
    prob = np.random.default_rng(0).permutation(np.linspace(0, 1, n))
    tabela = calibration_table(np.zeros(n), prob)
    assert tabela["bin"].tolist() == list(range(1, 11))
    assert tabela["n"].tolist() == tamanhos
    assert tabela["prob_media"].is_monotonic_increasing


def test_calibracao_compara_previsto_com_observado() -> None:
    # Faixa 1: previsto 0,2 e observado 0,1. Faixa 2: previsto 0,6 e observado 0,9.
    prob = np.repeat([0.6, 0.2], 10)
    y = np.array([1] * 9 + [0] + [1] + [0] * 9)
    tabela = calibration_table(y, prob, n_bins=2)
    assert tabela["prob_media"].tolist() == pytest.approx([0.2, 0.6])
    assert tabela["taxa_observada"].tolist() == pytest.approx([0.1, 0.9])
    assert tabela["diferenca"].tolist() == pytest.approx([0.1, -0.3])


@pytest.mark.parametrize(("desvio", "esperado"), [(0.0, False), (0.06, True), (-0.06, True)])
def test_recalibra_so_com_uma_faixa_fora_da_tolerancia(desvio: float, esperado: bool) -> None:
    # Dez faixas de 100 com taxa observada de 5%, 15%, ..., 95%.
    taxas = np.arange(5, 100, 10)
    y = np.concatenate([np.arange(100) < taxa for taxa in taxas]).astype(int)
    previstas = taxas / 100
    previstas[4] += desvio

    tabela = calibration_table(y, np.repeat(previstas, 100))

    assert tabela["diferenca"].abs().max() == pytest.approx(abs(desvio), abs=1e-12)
    assert needs_recalibration(tabela) is esperado


def test_desvio_igual_a_tolerancia_nao_recalibra() -> None:
    assert needs_recalibration(pd.DataFrame({"diferenca": [0.05, -0.05]})) is False
    assert needs_recalibration(pd.DataFrame({"diferenca": [0.55 - 0.50]})) is False
    assert needs_recalibration(pd.DataFrame({"diferenca": [0.0, 0.05001]})) is True
