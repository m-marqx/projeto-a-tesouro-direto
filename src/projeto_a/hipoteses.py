"""Teste de hipótese por canal e Kaplan-Meier, só com o período de treino."""

import logging
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection

from projeto_a import cortes
from projeto_a.config import CODIGO_COMPRA
from projeto_a.db import executar_sql
from projeto_a.estatistica import two_proportion_test
from projeto_a.privacidade import suprimir_grupo
from projeto_a.sobrevivencia import agrupar_raros, logrank, tabela_km
from projeto_a.variaveis import exigir_base_atual, gravar_csv

log = logging.getLogger(__name__)

ESTATISTICAS_CANAL = ("diff_pp", "ci_low_pp", "ci_high_pp", "z", "p_value", "cohen_h")
COLUNAS_CANAL = (
    "corte",
    "principal",
    "n_homebroker",
    "n_site",
    "n_misto",
    "suprimido_homebroker",
    "suprimido_site",
    "taxa_homebroker",
    "taxa_site",
    *ESTATISTICAS_CANAL,
)
COLUNAS_KM = (
    "grupo",
    "suprimido",
    "n_investidores",
    "tempo_dias",
    "sobrevivencia",
    "ic_inferior",
    "ic_superior",
    "em_risco",
)
COLUNAS_LOGRANK = ("n_grupos_elegiveis", "estatistica", "graus_liberdade", "p_valor")


def _p_valor(p: float) -> float:
    """Quatro algarismos significativos: casas fixas zerariam os p-valores pequenos."""
    return float(f"{p:.4g}")


def comparar_canais(conn: Connection) -> list[dict[str, object]]:
    """Uma linha por corte de treino, sem as taxas de canais pequenos nem a comparação deles.

    `populacao_cortes.csv` traz os abandonos do corte inteiro. Se de 1 a 99 investidores ficam sem
    taxa (canal pequeno ou `misto`), a dos outros canais também sai vazia: a subtração daria a
    deles (AD-014).
    """
    contagens = {
        (linha.corte, linha.canal): (linha.n, linha.abandonos)
        for linha in executar_sql(conn, "150_canal_predominante.sql")
    }
    datas = [c.data for c in cortes.CORTES if c.papel == "treino"]
    linhas = []
    for corte in datas:
        n_h, abandonos_h = contagens.get((corte, "homebroker"), (0, 0))
        n_s, abandonos_s = contagens.get((corte, "site"), (0, 0))
        n_m = contagens.get((corte, "misto"), (0, 0))[0]
        suprimido_h, suprimido_s = suprimir_grupo(n_h), suprimir_grupo(n_s)
        resto = n_m + n_h * suprimido_h + n_s * suprimido_s
        if resto and suprimir_grupo(resto):
            suprimido_h = suprimido_s = True
        linha: dict[str, object] = {
            "corte": corte,
            "principal": corte == max(datas),
            "n_homebroker": n_h,
            "n_site": n_s,
            "n_misto": n_m,
            "suprimido_homebroker": suprimido_h,
            "suprimido_site": suprimido_s,
            "taxa_homebroker": None if suprimido_h else round(abandonos_h / n_h, 4),
            "taxa_site": None if suprimido_s else round(abandonos_s / n_s, 4),
        }
        if not suprimido_h and not suprimido_s:
            teste = two_proportion_test(abandonos_h, n_h, abandonos_s, n_s)
            linha |= {c: round(teste[c], 4) for c in ESTATISTICAS_CANAL}
            linha["p_value"] = _p_valor(teste["p_value"])
        linhas.append(linha)
    return linhas


def ler_coorte(conn: Connection, inicio_cobertura: date) -> pd.DataFrame:
    """Coorte do Kaplan-Meier; entrada e censura saem de `CORTES`, sem data fixa."""
    resultado = executar_sql(
        conn,
        "160_coorte_km.sql",
        {
            "compra": CODIGO_COMPRA,
            "inicio_cobertura": inicio_cobertura,
            "fim_entrada_km": max(c.data for c in cortes.CORTES if c.papel == "treino"),
            "fim_observacao_km": next(c.data for c in cortes.CORTES if c.papel == "validacao"),
        },
    )
    return pd.DataFrame(resultado.all(), columns=list(resultado.keys()))


def analisar_coorte(coorte: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    """Linhas dos CSVs de sobrevivência e de log-rank, só com os grupos finais elegíveis."""
    coorte = coorte.assign(grupo=agrupar_raros(coorte["grupo"]))
    # Recontar: a união dos raros também pode ficar pequena.
    suprimidos = [g for g, n in coorte["grupo"].value_counts().items() if suprimir_grupo(n)]
    elegiveis = coorte[~coorte["grupo"].isin(suprimidos)]
    km = tabela_km(elegiveis).round(4).to_dict("records")
    teste = logrank(elegiveis)
    return (
        [
            *({"suprimido": False, **linha} for linha in km),
            *({"grupo": grupo, "suprimido": True} for grupo in suprimidos),
        ],
        [
            {
                "n_grupos_elegiveis": elegiveis["grupo"].nunique(),
                "estatistica": round(teste["estatistica"], 4),
                "graus_liberdade": teste["graus_liberdade"],
                "p_valor": _p_valor(teste["p_valor"]),
            }
        ],
    )


def rodar(conn: Connection, reports: Path) -> list[Path]:
    """Grava os três CSVs e devolve os caminhos. Exige a base atual (AD-010)."""
    base = exigir_base_atual(conn)
    canais = comparar_canais(conn)
    coorte = ler_coorte(conn, date.fromisoformat(base["carga"]["inicio_cobertura"]))
    log.info("Coorte do Kaplan-Meier: %d investidores", len(coorte))
    sobrevivencia, teste = analisar_coorte(coorte)
    caminhos = []
    for nome, colunas, linhas in (
        ("hipotese_canal.csv", COLUNAS_CANAL, canais),
        ("km_sobrevivencia.csv", COLUNAS_KM, sobrevivencia),
        ("km_logrank.csv", COLUNAS_LOGRANK, teste),
    ):
        gravar_csv(reports / nome, colunas, linhas)
        caminhos.append(reports / nome)
    return caminhos
