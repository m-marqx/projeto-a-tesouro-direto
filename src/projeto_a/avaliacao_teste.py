"""Avaliação única no corte de teste (comando `avaliar-teste`).

O registro em `teste_registro.json` é gravado em disco antes de qualquer leitura do teste. Outro
contexto só passa com autorização explícita, que acrescenta uma entrada (AVA-01, AD-010).
"""

import csv
import hashlib
import json
import logging
import math
import os
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.inspection import permutation_importance
from sklearn.metrics import brier_score_loss
from sqlalchemy import Connection, text

from projeto_a import cortes, variaveis
from projeto_a.amostra import bucket
from projeto_a.avaliacao import (
    calcular_metricas,
    calibration_table,
    capture_at_k,
    diferencas,
    group_audit,
    ordenar,
    paired_bootstrap,
    resumir,
)
from projeto_a.config import RAIZ, SEED
from projeto_a.db import CargaError
from projeto_a.modelos import BOOSTINGS, impressao, ranking
from projeto_a.privacidade import suprimir_grupo
from projeto_a.treino import (
    MANIFEST_MODELOS,
    MODELOS,
    entradas,
    gravar_tabela,
    montar_contexto,
)
from projeto_a.versoes import VersaoError, exigir_versao

log = logging.getLogger(__name__)

REGISTRO = "teste_registro.json"
METRICAS_TESTE = "metricas_teste.csv"
CAPTURA = "captura.csv"
ESTABILIDADE = "estabilidade.csv"
POPULACAO = "populacao_cortes.csv"
TOLERANCIA = 1e-4
COLUNAS_VALIDACAO = (
    "modelo",
    "cortes_de_treino",
    "n",
    "taxa_base",
    "pr_auc",
    "roc_auc",
    "brier",
    "captura_10",
)
COLUNAS_METRICAS = ("modelo", "metrica", "valor", "ic_inf", "ic_sup", "n_boot_validos")
DIMENSOES = ("genero", "faixa_etaria", "regiao")
MAX_IMPORTANCIA = 50_000
TAXAS_CALIBRACAO = ("prob_media", "taxa_observada", "diferenca", "brier")
_TEXTOS = {"modelo", "metrica", "cortes_de_treino", "impressao"}
_CONTAGENS = {"n", "n_boot_validos"}

Linha = dict[str, Any]


class TesteJaAvaliado(Exception):
    """O registro não permite ler o corte de teste neste contexto."""


class DivergenciaReproducao(Exception):
    """O mesmo contexto deu métricas diferentes das registradas."""


def ler_registro(caminho: Path) -> list[Linha]:
    """Entradas do registro; vazio só se o arquivo não existe. Ilegível é recusa, não vazio."""
    try:
        registro = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(registro, list):
            raise TypeError
        for entrada in registro:
            entrada["impressao"], entrada["validacao_referencia"]
            if entrada["sha256_metricas"] and not entrada["metricas_referencia"]:
                raise ValueError
    except FileNotFoundError:
        return []
    except (ValueError, TypeError, KeyError):
        raise TesteJaAvaliado(
            f"{caminho} está ilegível e pode registrar uma avaliação anterior: recupere o "
            "arquivo do git antes de avaliar o teste."
        ) from None
    return registro


def verificar_registro(registro: Sequence[Linha], identidade: str, nova: bool) -> str:
    """`primeira`, `nova` ou `repetida`, que também é a retomada de uma entrada incompleta.

    Só a última entrada conta. Com outro contexto e sem autorização, levanta `TesteJaAvaliado`.
    """
    if not registro:
        return "primeira"
    if nova:
        return "nova"
    if registro[-1]["impressao"] == identidade:
        return "repetida"
    raise TesteJaAvaliado(
        f"O teste já foi registrado com outro contexto ({registro[-1]['impressao'][:12]}, e não "
        f"{identidade[:12]}): os dados, o código ou os modelos mudaram. Só `avaliar-teste "
        "--nova-avaliacao` acrescenta outra avaliação, que o README precisa citar."
    )


def gravar_registro(caminho: Path, registro: Sequence[Linha]) -> None:
    """Troca o arquivo inteiro, já descarregado em disco, ou não muda nada."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    parcial = caminho.with_name(caminho.name + ".part")
    try:
        with parcial.open("w", encoding="utf-8", newline="\n") as arquivo:
            json.dump(registro, arquivo, ensure_ascii=False, indent=2, allow_nan=False)
            arquivo.write("\n")
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(parcial, caminho)
    finally:
        parcial.unlink(missing_ok=True)


def ler_referencia(caminho: Path, colunas: Sequence[str]) -> list[Linha]:
    """Linhas de um CSV do projeto só com `colunas`: textos, contagens inteiras e decimais."""

    def converter(coluna: str, valor: str) -> str | int | float | None:
        if coluna in _TEXTOS:
            return valor
        if not valor:
            return None
        return int(valor) if coluna in _CONTAGENS else float(valor)

    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return [{c: converter(c, linha[c]) for c in colunas} for linha in csv.DictReader(arquivo)]


def conferir_reproducao(referencia: Sequence[Linha], atual: Sequence[Linha], conjunto: str) -> None:
    """Exige as mesmas chaves, contagens e ausências, e decimais a até `TOLERANCIA`.

    A mensagem diz onde está a diferença, nunca os valores.
    """

    def igual(a: object, b: object) -> bool:
        if isinstance(a, float) and isinstance(b, float):
            # Arredondar tira o erro de ponto flutuante de uma diferença igual à tolerância.
            return round(abs(a - b), 9) <= TOLERANCIA
        return type(a) is type(b) and a == b

    onde = "número de linhas" if len(referencia) != len(atual) else None
    for esperada, linha in zip(referencia, atual, strict=False):
        for coluna in {**esperada, **linha}:
            nas_duas = coluna in esperada and coluna in linha
            if not (nas_duas and igual(esperada[coluna], linha[coluna])):
                rotulo = " ".join(str(linha[c]) for c in ("modelo", "metrica") if c in linha)
                onde = onde or f"{coluna} de {rotulo}"
    if onde:
        raise DivergenciaReproducao(
            f"Mesmo contexto, mas as métricas de {conjunto} divergem do registro ({onde}). O "
            "registro e os relatórios anteriores foram mantidos: investigue a diferença antes de "
            "pedir `--nova-avaliacao`."
        )


def concluir_registro(caminho: Path, identidade: str, metricas: Path) -> None:
    """Completa a última entrada com as métricas publicadas; uma já completa não é tocada."""
    registro = ler_registro(caminho)
    if not registro or registro[-1]["impressao"] != identidade:
        raise TesteJaAvaliado(
            f"A última entrada de {caminho} não é desta avaliação: o registro não foi concluído."
        )
    entrada = registro[-1]
    if entrada["sha256_metricas"]:
        return
    entrada["metricas_referencia"] = ler_referencia(metricas, COLUNAS_METRICAS)
    entrada["sha256_metricas"] = hashlib.sha256(metricas.read_bytes()).hexdigest()
    gravar_registro(caminho, registro)


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "desconhecido"


def carregar_modelos(
    metadados: Mapping[str, Any], models_dir: Path, reports_dir: Path
) -> tuple[Linha, Linha, list[Linha]]:
    """Contexto, modelos salvos e linhas de validação dos três modelos, se tudo é desta base.

    O contexto é refeito com os metadados do banco e os estimadores carregados. A impressão dele
    precisa ser a do manifesto, a dos modelos e a da linha escolhida de `validacao.csv`: elas só
    coincidem se um mesmo `treinar` terminou de publicar.
    """
    refazer = "rode `python -m projeto_a treinar` de novo."
    validacao_csv = reports_dir / "validacao.csv"
    for caminho in (models_dir / MANIFEST_MODELOS, models_dir / MODELOS, validacao_csv):
        if not caminho.is_file():
            raise VersaoError(f"{caminho} não existe: {refazer}")
    try:
        manifesto = json.loads((models_dir / MANIFEST_MODELOS).read_text(encoding="utf-8"))
        gravado, do_manifesto = manifesto["contexto"], manifesto["impressao"]
        versao = gravado["pipeline"]["versao_modelagem"]
        escolhido, concorrente = gravado["escolhido"], gravado["concorrente"]
    except (ValueError, KeyError, TypeError):
        raise VersaoError(f"{models_dir / MANIFEST_MODELOS} está ilegível: {refazer}") from None
    # Antes de carregar: modelos de outra versão do código podem nem abrir.
    exigir_versao("modelagem", versao)
    try:
        salvo = joblib.load(models_dir / MODELOS)
        modelos, calibrado, dos_modelos = (salvo[c] for c in ("modelos", "calibrado", "impressao"))
    except Exception:  # um pickle corrompido levanta quase qualquer tipo de erro
        raise VersaoError(f"{models_dir / MODELOS} está ilegível: {refazer}") from None
    try:
        linhas = ler_referencia(validacao_csv, (*COLUNAS_VALIDACAO, "impressao"))
    except (ValueError, KeyError, TypeError):
        raise VersaoError(f"{validacao_csv} está ilegível: {refazer}") from None

    contexto = montar_contexto(metadados, versao, modelos, escolhido, concorrente, calibrado)
    identidade = impressao(contexto)
    da_validacao = [(li["modelo"], li["impressao"]) for li in linhas if li["impressao"]]
    validacao = [
        {c: linha[c] for c in COLUNAS_VALIDACAO} for linha in linhas if linha["modelo"] in modelos
    ]
    if (
        do_manifesto != identidade
        or dos_modelos != identidade
        or da_validacao != [(escolhido, identidade)]
        or len(validacao) != len(modelos)
    ):
        raise VersaoError(f"Os modelos não são da base atual ou estão incompletos: {refazer}")
    return contexto, salvo, validacao


def ler_estabilidade(reports_dir: Path) -> pd.DataFrame:
    """Linhas de `estabilidade.csv`, se ela e `populacao_cortes.csv` podem receber o teste.

    Conferir antes do registro: a falta de um deles só depois de pontuar gastaria a avaliação.
    """
    atuais = [str(c.data) for c in cortes.CORTES]
    do_teste = {str(c.data) for c in cortes.CORTES if c.papel == "teste"}
    tabelas = {}
    for nome, comando in ((POPULACAO, "variaveis"), (ESTABILIDADE, "treinar")):
        try:
            tabelas[nome] = pd.read_csv(reports_dir / nome, dtype=str, keep_default_na=False)
            lidos = tabelas[nome]["corte"].tolist()
        except (OSError, ValueError, KeyError):
            lidos = []
        # A população já traz a linha do teste, pendente; a estabilidade, só depois de avaliar.
        serve = lidos == atuais if nome == POPULACAO else {*lidos, *do_teste} == {*atuais}
        if not serve:
            raise VersaoError(
                f"{reports_dir / nome} não existe ou não tem os cortes atuais: rode "
                f"`python -m projeto_a {comando}` de novo."
            )
    return tabelas[ESTABILIDADE]


def comparar_modelos(
    y: np.ndarray,
    escores: Mapping[str, np.ndarray],
    probs: Mapping[str, np.ndarray],
    concorrente: str,
) -> dict[str, pd.DataFrame]:
    """Métricas dos três modelos e os três pares fixos, com IC do bootstrap pareado."""
    hgb = next(nome for nome in escores if nome in BOOSTINGS)
    pares = [("logistica", "recencia"), (hgb, "recencia"), (hgb, "logistica")]
    pontual = calcular_metricas(y, escores, probs)
    boot = paired_bootstrap(y, escores, probs)
    return {
        METRICAS_TESTE: resumir(boot, pontual),
        "diferencas_teste.csv": diferencas(boot, pontual, pares, concorrente),
    }


def medir_captura(
    y: np.ndarray, escores: Mapping[str, np.ndarray], desempate: np.ndarray
) -> pd.DataFrame:
    """`capture_at_k` dos três modelos, com os quatro `k` padrão."""
    partes = []
    for nome, escore in escores.items():
        parte = capture_at_k(y, escore, desempate)
        parte.insert(0, "modelo", nome)
        partes.append(parte)
    return pd.concat(partes)


def medir_calibracao(y: np.ndarray, probs: Mapping[str, np.ndarray]) -> pd.DataFrame:
    """Decis e linha `todos` por modelo. Quem tem menos de 100 investidores sai só com o n.

    Descreve o teste. A decisão de recalibrar foi tomada na validação e não muda aqui (MOD-04).
    """
    partes = []
    for nome, prob in probs.items():
        brier = brier_score_loss(y, prob, pos_label=1)
        geral = calibration_table(y, prob, n_bins=1).assign(bin="todos", brier=brier)
        parte = pd.concat([calibration_table(y, prob).assign(brier=math.nan), geral])
        parte.insert(0, "modelo", nome)
        partes.append(parte)
    tabela = pd.concat(partes, ignore_index=True)
    suprimido = tabela["n"].map(suprimir_grupo)
    tabela.insert(2, "suprimido", suprimido)
    tabela.loc[suprimido, list(TAXAS_CALIBRACAO)] = math.nan
    return tabela


def auditar(
    conn: Connection,
    teste: pd.DataFrame,
    ranking_escolhido: np.ndarray,
    prob: np.ndarray,
    desempate: np.ndarray,
) -> pd.DataFrame:
    """`group_audit` do escolhido por gênero, faixa etária e região, com o top 20% global.

    Só aqui os atributos de `auditoria_cortes` são lidos, depois da pontuação (AUD-03).
    """
    atributos = pd.read_sql(
        text(
            f"SELECT codigo_investidor, {', '.join(DIMENSOES)} FROM auditoria_cortes"
            " WHERE corte = :corte"
        ),
        conn,
        params={"corte": teste["corte"].iloc[0]},
    )
    grupos = teste[["codigo_investidor"]].merge(
        atributos, how="left", on="codigo_investidor", validate="one_to_one"
    )
    selecionado = np.zeros(len(teste), dtype=bool)
    selecionado[ordenar(ranking_escolhido, desempate)[: math.ceil(0.20 * len(teste))]] = True
    y = teste["alvo"].to_numpy(dtype=int)
    tabela = group_audit(y, ranking_escolhido, prob, selecionado, grupos[list(DIMENSOES)])
    return tabela.astype({"n": "Int64", "positivos": "Int64"})


def medir_importancia(modelo: BaseEstimator, teste: pd.DataFrame) -> pd.DataFrame:
    """Queda do PR-AUC ao embaralhar cada variável, da maior para a menor.

    `modelo` é o escolhido sem calibrador, que não mudaria a ordem. Na recência o scorer usa
    `decision_function`, os dias brutos, como nos outros relatórios.
    """
    if len(teste) > MAX_IMPORTANCIA:
        teste = teste.sample(MAX_IMPORTANCIA, random_state=SEED)
    X, y = entradas(teste)
    resultado = permutation_importance(
        modelo,
        X,
        y,
        scoring="average_precision",
        n_repeats=5,
        random_state=SEED,
    )
    return pd.DataFrame(
        {
            "variavel": X.columns,
            "queda_media": resultado.importances_mean,
            "queda_desvio": resultado.importances_std,
        }
    ).sort_values("queda_media", ascending=False, kind="stable")


def completar_estabilidade(
    anterior: pd.DataFrame,
    tabelas: Mapping[str, pd.DataFrame],
    descricao: Mapping[str, object],
    escolhido: str,
    recalibrado: bool,
) -> pd.DataFrame:
    """Troca as linhas do teste pelas da avaliação única: recência e escolhido, sem repetir."""
    corte = next(c for c in cortes.CORTES if c.papel == "teste")
    metricas = tabelas[METRICAS_TESTE].pivot(index="modelo", columns="metrica", values="valor")
    captura = tabelas[CAPTURA].query("k == 0.10").set_index("modelo")["captura"]
    novas = [
        {"corte": str(corte.data), "papel": corte.papel, "modelo": nome}
        | {**descricao, **metricas.loc[nome], "captura_10": captura[nome]}
        | {"calibrado": recalibrado and nome == escolhido}
        for nome in dict.fromkeys(("recencia", escolhido))
    ]
    return pd.concat(
        [
            anterior[anterior["corte"] != str(corte.data)],
            pd.DataFrame(novas, columns=anterior.columns).astype(object),
        ]
    )


def rodar_avaliacao(
    conn: Connection,
    models_dir: Path,
    reports_dir: Path,
    nova_avaliacao: bool = False,
    registro_path: Path | None = None,
    adiar_conclusao: bool = False,
) -> list[Path]:
    """Pontua o teste uma vez e publica os relatórios. A ordem das etapas é a proteção.

    `adiar_conclusao` deixa a entrada incompleta para quem publica depois chamar
    `concluir_registro`.
    """
    registro_path = registro_path or reports_dir / REGISTRO
    variaveis.checar_colunas(variaveis.FEATURES)
    metadados = variaveis.exigir_base_atual(conn)
    contexto, salvo, validacao = carregar_modelos(metadados, models_dir, reports_dir)
    estabilidade = ler_estabilidade(reports_dir)
    identidade = impressao(contexto)
    escolhido = contexto["escolhido"]

    registro = ler_registro(registro_path)
    situacao = verificar_registro(registro, identidade, nova_avaliacao)
    if situacao == "repetida":
        conferir_reproducao(registro[-1]["validacao_referencia"], validacao, "validação")
    else:
        registro.append(
            {
                "data": datetime.now(UTC).isoformat(timespec="seconds"),
                "commit": _commit(),
                "modelo": escolhido,
                "contexto": contexto,
                "impressao": identidade,
                "validacao_referencia": validacao,
                "metricas_referencia": None,
                "sha256_metricas": None,
            }
        )
        gravar_registro(registro_path, registro)
    log.info("Registro do teste: avaliação %s, impressão %s", situacao, identidade[:12])

    # Daqui em diante o teste é lido. Nenhum log ou erro traz número calculado com ele.
    teste = variaveis.ler_base(conn, ["teste"])
    if teste.empty:
        raise CargaError("base_modelo sem o corte de teste: rode `python -m projeto_a variaveis`.")
    X, y = entradas(teste)
    modelos, calibrado = salvo["modelos"], salvo["calibrado"]
    escores = {nome: ranking(modelo, X) for nome, modelo in modelos.items()}
    probs = {
        # A sigmoide não muda a ordem: só a probabilidade do escolhido vem do calibrador.
        nome: (calibrado if calibrado and nome == escolhido else modelo).predict_proba(X)[:, 1]
        for nome, modelo in modelos.items()
    }
    log.info("Teste pontuado: %d investidores", len(teste))
    tabelas = comparar_modelos(y, escores, probs, contexto["concorrente"])
    desempate = teste["codigo_investidor"].map(bucket).to_numpy()
    tabelas[CAPTURA] = medir_captura(y, escores, desempate)
    tabelas["calibracao.csv"] = medir_calibracao(y, probs)
    log.info("Métricas, bootstrap, captura e calibração prontos")
    tabelas["auditoria.csv"] = auditar(conn, teste, escores[escolhido], probs[escolhido], desempate)
    tabelas["importancia.csv"] = medir_importancia(modelos[escolhido], teste)
    log.info("Auditoria e importância prontas")
    descricao = {
        "cortes_de_treino": validacao[0]["cortes_de_treino"],
        "n": len(y),
        "taxa_base": float(y.mean()),
    }
    tabelas[ESTABILIDADE] = completar_estabilidade(
        estabilidade, tabelas, descricao, escolhido, calibrado is not None
    )

    with tempfile.TemporaryDirectory(dir=reports_dir, prefix=".avaliar-teste-") as pasta:
        for nome, tabela in tabelas.items():
            gravar_tabela(tabela, Path(pasta) / nome)
        if situacao == "repetida" and registro[-1]["sha256_metricas"]:
            conferir_reproducao(
                registro[-1]["metricas_referencia"],
                ler_referencia(Path(pasta) / METRICAS_TESTE, COLUNAS_METRICAS),
                "teste",
            )
        shutil.copy(reports_dir / POPULACAO, pasta)
        variaveis.completar_populacao_teste(conn, teste, Path(pasta) / POPULACAO)
        # Depois da última leitura do banco e antes de publicar.
        if variaveis.exigir_base_atual(conn) != metadados:
            raise VersaoError("A base mudou durante a avaliação: rode `treinar` de novo.")
        exigir_versao("modelagem", contexto["pipeline"]["versao_modelagem"])
        # A população vai por último: só passa a `avaliado` com o resto publicado.
        nomes = [*tabelas, POPULACAO]
        for nome in nomes:
            (Path(pasta) / nome).replace(reports_dir / nome)
    if not adiar_conclusao:
        concluir_registro(registro_path, identidade, reports_dir / METRICAS_TESTE)
    return [*(reports_dir / nome for nome in nomes), registro_path]
