"""Métricas, captura, calibração e auditoria dos modelos, como funções puras (AD-009)."""

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from projeto_a.privacidade import MIN_GRUPO

METRICAS = ("pr_auc", "roc_auc", "brier")
COLUNAS_AUDITORIA = (
    "dimensao",
    "grupo",
    "suprimido",
    "n",
    "positivos",
    "taxa_base",
    "prob_media",
    "diferenca",
    "pr_auc",
    "recall_top20",
    "taxa_selecao_top20",
    "relevante",
)
TAXAS_AUDITORIA = ("taxa_base", "prob_media", "pr_auc", "recall_top20", "taxa_selecao_top20")
CASAS_AUDITORIA = (3, 2)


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
    # Sem arredondar, 0,55 - 0,50 passa de 0,05 no ponto flutuante.
    return bool((tabela["diferenca"].abs().round(12) > tol).any())


def calcular_metricas(
    y: np.ndarray, ranking: Mapping[str, np.ndarray], prob: Mapping[str, np.ndarray]
) -> dict[tuple[str, str], float]:
    """Valor de cada (modelo, métrica).

    As de ordenação são NaN quando `y` tem uma só classe, e o Brier, sem `prob` do modelo.
    """
    duas_classes = 0 < y.sum() < len(y)
    valores = {}
    for modelo in ranking:
        for nome, funcao in (("pr_auc", average_precision_score), ("roc_auc", roc_auc_score)):
            valores[modelo, nome] = float(funcao(y, ranking[modelo])) if duas_classes else math.nan
        valores[modelo, "brier"] = (
            float(brier_score_loss(y, prob[modelo], pos_label=1)) if modelo in prob else math.nan
        )
    return valores


def paired_bootstrap(
    y: np.ndarray,
    ranking: Mapping[str, np.ndarray],
    prob: Mapping[str, np.ndarray],
    n_boot: int = 1000,
    seed: int = 42,
) -> pd.DataFrame:
    """Métricas em `n_boot` reamostragens das linhas, com os mesmos índices em todos os modelos.

    Uma linha por (reamostragem, modelo, métrica).
    """
    rng = np.random.default_rng(seed)
    linhas = []
    for reamostragem in range(n_boot):
        indices = rng.integers(0, len(y), len(y))
        valores = calcular_metricas(
            y[indices],
            {modelo: escore[indices] for modelo, escore in ranking.items()},
            {modelo: escore[indices] for modelo, escore in prob.items()},
        )
        linhas += [(reamostragem, *chave, valor) for chave, valor in valores.items()]
    return pd.DataFrame(linhas, columns=["reamostragem", "modelo", "metrica", "valor"])


def _intervalo(valores: pd.Series) -> dict[str, float | int]:
    """IC percentil de 95% das reamostragens em que a métrica existe."""
    validos = valores.dropna()
    return {
        "ic_inf": float(validos.quantile(0.025)),
        "ic_sup": float(validos.quantile(0.975)),
        "n_boot_validos": len(validos),
    }


def resumir(boot: pd.DataFrame, pontual: Mapping[tuple[str, str], float]) -> pd.DataFrame:
    """Valor na amostra completa, de `calcular_metricas`, com o IC de `paired_bootstrap`."""
    amostras = boot.pivot(index="reamostragem", columns=["modelo", "metrica"], values="valor")
    return pd.DataFrame(
        {"modelo": modelo, "metrica": metrica, "valor": valor}
        | _intervalo(amostras[modelo, metrica])
        for (modelo, metrica), valor in pontual.items()
    )


def diferencas(
    boot: pd.DataFrame,
    pontual: Mapping[tuple[str, str], float],
    pares: Iterable[tuple[str, str]],
    concorrente: str,
) -> pd.DataFrame:
    """Diferença `a - b` de cada par por métrica, calculada dentro de cada reamostragem.

    `principal` marca o par do `concorrente` contra a recência. No Brier, menor é melhor.
    """
    amostras = boot.pivot(index="reamostragem", columns=["modelo", "metrica"], values="valor")
    pares = list(pares)
    linhas = []
    for metrica in METRICAS:
        for a, b in pares:
            intervalo = _intervalo(amostras[a, metrica] - amostras[b, metrica])
            linhas.append(
                {
                    "par": f"{a} - {b}",
                    "metrica": metrica,
                    "diferenca": pontual[a, metrica] - pontual[b, metrica],
                    "ic_inf": intervalo["ic_inf"],
                    "ic_sup": intervalo["ic_sup"],
                    "ic_exclui_zero": intervalo["ic_inf"] > 0 or intervalo["ic_sup"] < 0,
                    "n_boot_validos": intervalo["n_boot_validos"],
                    "principal": (a, b) == (concorrente, "recencia"),
                }
            )
    return pd.DataFrame(linhas)


def _intervalo_do_resto(
    linhas: Sequence[Mapping[str, Any]],
    coluna: str,
    casas: int,
    total: int,
    minimo: int,
    sem_taxa: int,
) -> tuple[int, int]:
    """Menor e maior contagem do resto que o total e as taxas arredondadas admitem.

    `minimo` é a menor contagem de um grupo com taxa e `sem_taxa`, o máximo dos grupos com n e sem.
    """
    menor, maior = total - sem_taxa, total
    for linha in linhas:
        possiveis = np.arange(minimo, linha["n"] + 1)
        taxas = np.round(possiveis / linha["n"], casas)
        possiveis = possiveis[taxas == np.round(linha[coluna], casas)]
        menor, maior = menor - possiveis[-1], maior - possiveis[0]
    return menor, maior


def _soma_prob_do_resto(
    linhas: Sequence[Mapping[str, Any]], casas: int, total: float, sem_taxa: int
) -> tuple[float, float]:
    """Como `_intervalo_do_resto`, para a soma das probabilidades previstas, que não é inteira."""
    meia = 0.5 / 10**casas
    medias = [(linha["n"], np.round(linha["prob_media"], casas)) for linha in linhas]
    menor = total - sem_taxa - sum(n * min(1.0, media + meia) for n, media in medias)
    return menor, total - sum(n * max(0.0, media - meia) for n, media in medias)


def _proteger_resto(
    linhas: Sequence[dict[str, Any]],
    positivos: int,
    selecionados: int,
    soma_prob: float,
    resto: int,
    min_pos: int,
) -> None:
    """Impede deduzir por subtração positivos, selecionados e probabilidade do resto (AD-014).

    O resto são os investidores sem taxa publicada. Tira `positivos` das linhas da dimensão e
    arredonda as taxas. Com cada precisão, refaz a conta de quem lê o relatório: do total do corte,
    tira o menor e o maior número que cada taxa publicada admite. Se um dos três intervalos não vai
    de 0 a `resto`, tenta menos casas; sem nenhuma que sirva, as taxas ficam vazias.
    """
    com_taxa = [linha for linha in linhas if "taxa_base" in linha]
    # Grupo com n, mas sem taxa: o leitor sabe só que tem menos de `min_pos` positivos.
    poucos = [linha["n"] for linha in linhas if "n" in linha and "taxa_base" not in linha]
    contas = (
        ("taxa_base", positivos, min_pos, len(poucos) * (min_pos - 1)),
        ("taxa_selecao_top20", selecionados, 0, sum(poucos)),
    )
    for linha in linhas:
        linha.pop("positivos", None)
    for casas in CASAS_AUDITORIA:
        intervalos = [
            _intervalo_do_resto(com_taxa, coluna, casas, *conta) for coluna, *conta in contas
        ]
        intervalos.append(_soma_prob_do_resto(com_taxa, casas, soma_prob, sum(poucos)))
        if all(menor <= 0 and maior >= resto for menor, maior in intervalos):
            for linha in com_taxa:
                linha |= {coluna: np.round(linha[coluna], casas) for coluna in TAXAS_AUDITORIA}
                # Dos valores arredondados: a diferença exata daria outra estimativa da taxa.
                linha["diferenca"] = np.round(linha["prob_media"] - linha["taxa_base"], casas)
            return
    for linha in com_taxa:
        linha |= dict.fromkeys((*TAXAS_AUDITORIA, "diferenca"), math.nan)


def group_audit(
    y: np.ndarray,
    ranking: np.ndarray,
    prob: np.ndarray,
    selecionado: np.ndarray,
    grupos: pd.DataFrame,
    min_n: int = MIN_GRUPO,
    min_pos: int = 20,
    tol: float = 0.05,
) -> pd.DataFrame:
    """Desempenho por valor de cada coluna de `grupos`, nas mesmas linhas de `y`.

    `selecionado` marca o top 20% global. Quem não tem valor numa dimensão fica fora dela, mas
    conta no recall global. Com n < `min_n` sai só o nome do grupo (AD-008); com menos de
    `min_pos` positivos, só n e positivos. Se de 1 a `min_n` - 1 investidores ficam sem taxa numa
    dimensão, ela sai sem positivos e com taxas arredondadas (AD-014).
    """
    # O `ranking` é separado porque o PR-AUC da recência usa os dias brutos, não a probabilidade.
    dados = pd.DataFrame(
        {"y": y, "ranking": ranking, "prob": prob, "selecionado": np.asarray(selecionado, bool)}
    )
    recall_global = dados.loc[dados["y"] == 1, "selecionado"].mean()
    linhas = []
    for dimensao in grupos:
        da_dimensao = []
        for grupo, parte in dados.groupby(grupos[dimensao].to_numpy()):
            n, positivos = len(parte), int(parte["y"].sum())
            linha = {"dimensao": dimensao, "grupo": grupo, "suprimido": n < min_n}
            if n >= min_n:
                linha |= {"n": n, "positivos": positivos}
            if n >= min_n and positivos >= min_pos:
                diferenca = parte["prob"].mean() - parte["y"].mean()
                recall = parte.loc[parte["y"] == 1, "selecionado"].mean()
                desvio = max(abs(diferenca), abs(recall - recall_global))
                linha |= {
                    "taxa_base": positivos / n,
                    "prob_media": parte["prob"].mean(),
                    "diferenca": diferenca,
                    "pr_auc": average_precision_score(parte["y"], parte["ranking"]),
                    "recall_top20": recall,
                    "taxa_selecao_top20": parte["selecionado"].mean(),
                    "relevante": bool(round(desvio, 12) > tol),
                }
            da_dimensao.append(linha)
        resto = len(dados) - sum(linha.get("n", 0) for linha in da_dimensao)
        if 0 < resto < min_n:
            contagens = int(dados["y"].sum()), int(dados["selecionado"].sum())
            totais = *contagens, float(dados["prob"].sum())
            _proteger_resto(da_dimensao, *totais, resto, min_pos)
        linhas += da_dimensao
    return pd.DataFrame(linhas, columns=COLUNAS_AUDITORIA)
