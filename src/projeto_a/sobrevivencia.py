"""Kaplan-Meier e log-rank da coorte de novos investidores.

A coorte tem uma linha por investidor, com `grupo`, `duracao_dias` e `evento` (1 = voltou a
comprar, 0 = censura). A supressão de grupos pequenos (AD-008) é de quem publica.
"""

import math
from collections.abc import Sequence

import pandas as pd
from lifelines import KaplanMeierFitter
from lifelines.statistics import multivariate_logrank_test

from projeto_a.privacidade import MIN_GRUPO


def agrupar_raros(grupos: pd.Series, min_n: int = MIN_GRUPO) -> pd.Series:
    """Troca por `outros` os grupos com menos de `min_n` linhas."""
    tamanhos = grupos.map(grupos.value_counts())
    return grupos.where(tamanhos >= min_n, "outros")


def tabela_km(coorte: pd.DataFrame, tempos: Sequence[int] = (30, 90, 180, 365)) -> pd.DataFrame:
    """Sobrevivência com IC de 95% e número em risco de cada grupo em cada tempo."""
    linhas = []
    for grupo, dados in coorte.groupby("grupo", observed=True):
        km = KaplanMeierFitter().fit(dados["duracao_dias"], dados["evento"])
        # A curva só muda nos tempos observados: vale o último IC até t.
        ic = km.confidence_interval_survival_function_.asof(list(tempos))
        sobrevivencia = km.survival_function_at_times(tempos)
        for t in tempos:
            linhas.append(
                {
                    "grupo": grupo,
                    "n_investidores": len(dados),
                    "tempo_dias": t,
                    "sobrevivencia": sobrevivencia.loc[t],
                    "ic_inferior": ic.loc[t].iloc[0],
                    "ic_superior": ic.loc[t].iloc[1],
                    "em_risco": int((dados["duracao_dias"] >= t).sum()),
                }
            )
    colunas = [
        "grupo", "n_investidores", "tempo_dias", "sobrevivencia", "ic_inferior", "ic_superior",
        "em_risco",
    ]  # fmt: skip
    return pd.DataFrame(linhas, columns=colunas)


def logrank(coorte: pd.DataFrame) -> dict[str, float]:
    """Compara as curvas de todos os grupos. Com menos de dois, não há teste: tudo `NaN`."""
    grupos = coorte["grupo"].nunique()
    if grupos < 2:
        return dict.fromkeys(("estatistica", "graus_liberdade", "p_valor"), math.nan)
    teste = multivariate_logrank_test(coorte["duracao_dias"], coorte["grupo"], coorte["evento"])
    return {
        "estatistica": float(teste.test_statistic),
        "graus_liberdade": grupos - 1,
        "p_valor": float(teste.p_value),
    }
