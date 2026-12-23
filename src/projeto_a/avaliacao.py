"""Métricas, captura, calibração e auditoria dos modelos, como funções puras (AD-009)."""

import math
from collections.abc import Sequence

import numpy as np
import pandas as pd


def ordenar(ranking: np.ndarray, desempate: np.ndarray) -> np.ndarray:
    """Posições do maior para o menor escore; no empate, `desempate` crescente."""
    return np.lexsort((desempate, -np.asarray(ranking)))


def capture_at_k(
    y: np.ndarray,
    ranking: np.ndarray,
    desempate: np.ndarray,
    ks: Sequence[float] = (0.05, 0.10, 0.20, 0.30),
) -> pd.DataFrame:
    """Resultado de contatar a fração `k` com os maiores escores, uma linha por `k`."""
    if invalidos := [k for k in ks if not 0 < k <= 1]:
        raise ValueError(f"k deve estar em (0, 1], recebido {invalidos}")
    y_ordenado = np.asarray(y)[ordenar(ranking, desempate)]
    total, positivos = len(y_ordenado), int(y_ordenado.sum())
    linhas = []
    for k in ks:
        n = min(total, math.ceil(k * total))
        capturados = int(y_ordenado[:n].sum())
        precisao = capturados / n
        linhas.append(
            {
                "k": k,
                "n_contatados": n,
                "positivos_capturados": capturados,
                "captura": capturados / positivos if positivos else math.nan,
                "precisao": precisao,
                "lift": precisao * total / positivos if positivos else math.nan,
                "teto": min(1.0, n / positivos) if positivos else math.nan,
            }
        )
    return pd.DataFrame(linhas)


def calibration_table(y: np.ndarray, prob: np.ndarray, n_bins: int = 10) -> pd.DataFrame:
    """Previsto e observado em `n_bins` faixas de probabilidade com o mesmo n (±1).

    `diferenca` é previsto − observado, como na auditoria.
    """
    y, prob = np.asarray(y), np.asarray(prob)
    linhas = []
    for i, posicoes in enumerate(np.array_split(np.argsort(prob, kind="stable"), n_bins), 1):
        prob_media, taxa = float(prob[posicoes].mean()), float(y[posicoes].mean())
        linhas.append(
            {
                "bin": i,
                "n": len(posicoes),
                "prob_media": prob_media,
                "taxa_observada": taxa,
                "diferenca": prob_media - taxa,
            }
        )
    return pd.DataFrame(linhas)


def needs_recalibration(tabela: pd.DataFrame, tol: float = 0.05) -> bool:
    """Diz se alguma faixa de `calibration_table` tem desvio absoluto maior que `tol`."""
    return bool((tabela["diferenca"].abs() > tol).any())
