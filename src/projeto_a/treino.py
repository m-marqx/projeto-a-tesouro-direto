"""Treino e escolha dos modelos (comando `treinar`)."""

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

from projeto_a import cortes, variaveis
from projeto_a.amostra import bucket
from projeto_a.avaliacao import (
    calcular_metricas,
    calibration_table,
    capture_at_k,
    needs_recalibration,
)
from projeto_a.config import SEED
from projeto_a.modelos import BOOSTINGS, CANDIDATOS, construir_modelo, ranking, selecionar

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResultadoTreino:
    """Os seis modelos-base, as escolhas feitas na validação e o calibrador do escolhido."""

    modelos: dict[str, BaseEstimator]
    escolhido: str
    concorrente: str
    hgb_ref: str
    calibrado: CalibratedClassifierCV | None
    validacao: pd.DataFrame


def _entradas(base: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    return base[list(variaveis.FEATURES)], base["alvo"].to_numpy(dtype=int)


def ajustar(nome: str, treino: pd.DataFrame, seed: int) -> BaseEstimator:
    """Ajusta o candidato com as linhas de `treino`; os códigos só contam categorias raras."""
    inicio = time.perf_counter()
    X, y = _entradas(treino)
    codigos = treino["codigo_investidor"].to_numpy()
    metadados = {} if nome == "recencia" else {"raras__codigos": codigos}
    modelo = construir_modelo(nome, seed).fit(X, y, **metadados)
    log.info("%s: ajustado em %d linhas, %.1f s", nome, len(X), time.perf_counter() - inicio)
    return modelo


def _descrever(cortes_de_treino: Sequence[object], y: np.ndarray) -> dict[str, object]:
    return {
        "cortes_de_treino": ";".join(str(corte) for corte in sorted(cortes_de_treino)),
        "n": len(y),
        "taxa_base": float(y.mean()),
    }


def _medir(
    y: np.ndarray, escore: np.ndarray, prob: np.ndarray | None, codigos: pd.Series
) -> dict[str, float]:
    """PR-AUC, ROC-AUC, Brier e captura a 10% de um modelo."""
    metricas = calcular_metricas(y, {"m": escore}, {} if prob is None else {"m": prob})
    captura = capture_at_k(y, escore, codigos.map(bucket).to_numpy(), ks=(0.10,))
    return {nome: valor for (_, nome), valor in metricas.items()} | {
        "captura_10": captura.loc[0, "captura"]
    }


def treinar(base: pd.DataFrame, seed: int = SEED) -> ResultadoTreino:
    """Ajusta os candidatos só no treino e decide escolha e recalibração só na validação."""
    variaveis.checar_colunas(variaveis.FEATURES)
    treino, validacao = (base[base["papel"] == papel] for papel in ("treino", "validacao"))
    modelos = {nome: ajustar(nome, treino, seed) for nome in CANDIDATOS}

    X, y = _entradas(validacao)
    descricao = _descrever(treino["corte"].unique(), y)
    linhas = [
        {"modelo": nome, **descricao}
        | _medir(
            y, ranking(modelo, X), modelo.predict_proba(X)[:, 1], validacao["codigo_investidor"]
        )
        for nome, modelo in modelos.items()
    ]
    tabela = pd.DataFrame(linhas)

    pr_auc = dict(zip(tabela["modelo"], tabela["pr_auc"], strict=True))
    escolhido = selecionar(pr_auc)
    concorrente = selecionar({nome: v for nome, v in pr_auc.items() if nome != "recencia"})
    hgb_ref = selecionar({nome: pr_auc[nome] for nome in BOOSTINGS})

    modelo = modelos[escolhido]
    calibrado = None
    if needs_recalibration(calibration_table(y, modelo.predict_proba(X)[:, 1])):
        calibrado = CalibratedClassifierCV(FrozenEstimator(modelo), method="sigmoid").fit(X, y)
    log.info(
        "Escolhido: %s; concorrente: %s; recalibrado: %s",
        escolhido,
        concorrente,
        calibrado is not None,
    )
    tabela["escolhido"] = tabela["modelo"] == escolhido
    tabela["concorrente"] = tabela["modelo"] == concorrente
    tabela["recalibrado"] = tabela["escolhido"] & (calibrado is not None)
    return ResultadoTreino(modelos, escolhido, concorrente, hgb_ref, calibrado, tabela)


def estabilidade(base: pd.DataFrame, escolhido: str, seed: int = SEED) -> pd.DataFrame:
    """Desempenho em cada corte até a validação, com ajuste só nos treinos anteriores a ele.

    O primeiro corte não tem treino anterior: só a recência, pelos dias e sem Brier. As
    probabilidades são as do modelo sem calibrador.
    """
    variaveis.checar_colunas(variaveis.FEATURES)
    anteriores: list[object] = []
    linhas = []
    for corte in (c for c in cortes.CORTES if c.papel != "teste"):
        avaliado = base[base["corte"] == corte.data]
        treino = base[base["corte"].isin(anteriores)]
        X, y = _entradas(avaliado)
        for nome in dict.fromkeys(("recencia", escolhido) if anteriores else ("recencia",)):
            modelo = ajustar(nome, treino, seed) if anteriores else construir_modelo(nome, seed)
            prob = modelo.predict_proba(X)[:, 1] if anteriores else None
            linhas.append(
                {
                    "corte": corte.data,
                    "papel": corte.papel,
                    "modelo": nome,
                    **_descrever(anteriores, y),
                    **_medir(y, ranking(modelo, X), prob, avaliado["codigo_investidor"]),
                    "calibrado": False,
                }
            )
        anteriores.append(corte.data)
    return pd.DataFrame(linhas)
