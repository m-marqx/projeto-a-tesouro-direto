"""Treino e escolha dos modelos (comando `treinar`)."""

import inspect
import json
import logging
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sqlalchemy import Connection

from projeto_a import cortes, variaveis
from projeto_a.amostra import bucket
from projeto_a.avaliacao import (
    calcular_metricas,
    calibration_table,
    capture_at_k,
    group_audit,
    needs_recalibration,
    paired_bootstrap,
)
from projeto_a.config import SEED
from projeto_a.db import CargaError
from projeto_a.modelos import (
    BOOSTINGS,
    CANDIDATOS,
    configuracao,
    construir_modelo,
    impressao,
    ranking,
    selecionar,
)
from projeto_a.versoes import VersaoError, exigir_versao, versao_etapa

log = logging.getLogger(__name__)

MODELOS = "modelos.joblib"
MANIFEST_MODELOS = "manifest_modelos.json"


@dataclass(frozen=True)
class ResultadoTreino:
    """Os seis modelos-base, as escolhas feitas na validação e o calibrador do escolhido."""

    modelos: dict[str, BaseEstimator]
    escolhido: str
    concorrente: str
    hgb_ref: str
    calibrado: CalibratedClassifierCV | None
    validacao: pd.DataFrame


def entradas(base: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """X com as variáveis do modelo e y com o alvo."""
    return base[list(variaveis.FEATURES)], base["alvo"].to_numpy(dtype=int)


def ajustar(nome: str, treino: pd.DataFrame, seed: int) -> BaseEstimator:
    """Ajusta o candidato com as linhas de `treino`; os códigos só contam categorias raras."""
    inicio = time.perf_counter()
    X, y = entradas(treino)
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

    X, y = entradas(validacao)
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
        X, y = entradas(avaliado)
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


def montar_contexto(
    metadados: Mapping[str, Any],
    versao_modelagem: str,
    modelos: Mapping[str, BaseEstimator],
    escolhido: str,
    concorrente: str,
    calibrado: CalibratedClassifierCV | None,
) -> dict[str, Any]:
    """Tudo que identifica a avaliação (AD-010), com as versões gravadas na carga e na base.

    `modelos` são os três avaliados no teste.
    """
    carga = metadados["carga"]
    funcoes = (
        paired_bootstrap,
        capture_at_k,
        calibration_table,
        needs_recalibration,
        group_audit,
    )
    return {
        "dados": sorted([i["dataset"], i["id"], i["sha256"]] for i in carga["manifesto"]),
        "amostra": {"pct": carga["pct"], "sal": carga["sal"]},
        "inicio_cobertura": carga["inicio_cobertura"],
        "fim_cobertura": carga["fim_cobertura"],
        "cortes": metadados["cortes"],
        "meses_historico_vencimentos": metadados["meses_historico_vencimentos"],
        "codigo_compra": metadados["codigo_compra"],
        "features": metadados["features"],
        "pipeline": {
            "versao_carga": carga["versao_carga"],
            "versao_base": metadados["versao_base"],
            "versao_modelagem": versao_modelagem,
        },
        "modelos": {
            nome: {
                "estimador": configuracao(modelo),
                "calibrador": configuracao(calibrado if nome == escolhido else None),
            }
            for nome, modelo in modelos.items()
        },
        "escolhido": escolhido,
        "concorrente": concorrente,
        "avaliacao": {
            funcao.__name__: {
                nome: configuracao(parametro.default)
                for nome, parametro in inspect.signature(funcao).parameters.items()
                if parametro.default is not parametro.empty
            }
            for funcao in funcoes
        },
    }


def gravar_tabela(tabela: pd.DataFrame, caminho: Path) -> None:
    """CSV com seis casas nos decimais, para duas execuções darem o mesmo texto."""

    def formatar(valor: object) -> object:
        decimal = isinstance(valor, float) and not math.isnan(valor)
        return f"{valor:.6f}" if decimal else valor

    variaveis.gravar_csv(
        caminho,
        tabela.columns,
        (
            {coluna: formatar(valor) for coluna, valor in linha.items()}
            for linha in tabela.to_dict("records")
        ),
    )


def rodar_treino(conn: Connection, models_dir: Path, reports_dir: Path) -> list[Path]:
    """Treina com a base atual e publica modelos, manifesto, validação e estabilidade."""
    versao = versao_etapa("modelagem")
    metadados = variaveis.exigir_base_atual(conn)
    base = variaveis.ler_base(conn, ["treino", "validacao"])
    if set(base["corte"]) != {c.data for c in cortes.CORTES if c.papel != "teste"}:
        raise CargaError(
            "base_modelo sem algum corte de treino ou validação: rode `python -m projeto_a "
            "variaveis`."
        )
    resultado = treinar(base)
    janelas = estabilidade(base, resultado.escolhido)

    if variaveis.exigir_base_atual(conn) != metadados:
        raise VersaoError("A base mudou durante o treino: rode `treinar` de novo.")
    exigir_versao("modelagem", versao)
    avaliados = {
        nome: resultado.modelos[nome] for nome in ("recencia", "logistica", resultado.hgb_ref)
    }
    contexto = montar_contexto(
        metadados,
        versao,
        avaliados,
        resultado.escolhido,
        resultado.concorrente,
        resultado.calibrado,
    )
    identidade = impressao(contexto)
    validacao = resultado.validacao.assign(
        impressao=np.where(resultado.validacao["escolhido"], identidade, "")
    )

    models_dir.mkdir(parents=True, exist_ok=True)
    caminhos = [models_dir / MODELOS, models_dir / MANIFEST_MODELOS]
    parciais = [caminho.with_name(caminho.name + ".part") for caminho in caminhos]
    try:
        # A impressão vai nos dois arquivos: uma troca interrompida entre eles é detectável.
        joblib.dump(
            {
                "impressao": identidade,
                "modelos": avaliados,
                "calibrado": resultado.calibrado,
            },
            parciais[0],
        )
        parciais[1].write_text(
            json.dumps(
                {"contexto": contexto, "impressao": identidade}, ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
        gravar_tabela(validacao, reports_dir / "validacao.csv")
        gravar_tabela(janelas, reports_dir / "estabilidade.csv")
        for parcial, caminho in zip(parciais, caminhos, strict=True):
            parcial.replace(caminho)
    finally:
        for parcial in parciais:
            parcial.unlink(missing_ok=True)
    return [*caminhos, reports_dir / "validacao.csv", reports_dir / "estabilidade.csv"]
