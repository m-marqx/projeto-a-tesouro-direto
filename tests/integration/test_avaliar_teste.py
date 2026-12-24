"""`avaliar-teste` pela CLI no cenário volumoso (AVA-01 a AVA-04, AD-010).

Cada comando SQL é anotado com o registro que havia em disco naquele momento. Assim os testes
provam que a entrada existe antes da primeira leitura do teste e que as recusas não leem nada.
"""

import json
import math
import re
import shutil
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import partial, wraps
from hashlib import sha256
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.utils import Bunch
from sqlalchemy import Connection, Engine, event, text

from projeto_a import avaliacao_teste, config, modelos, treino, variaveis
from projeto_a.__main__ import main
from projeto_a.amostra import bucket
from projeto_a.avaliacao import calibration_table, paired_bootstrap
from projeto_a.avaliacao_teste import concluir_registro, rodar_avaliacao
from projeto_a.config import RAIZ
from projeto_a.modelos import CANDIDATOS, Recencia
from projeto_a.variaveis import FEATURES
from tests.fixtures.sintetico import cenario_volumoso, codigos_na_amostra, gravar_lote, operacao
from tests.integration.conftest import apontar, foto, ler_csv, manifesto

pytestmark = pytest.mark.integration

REGISTRO = "reports/teste_registro.json"
METRICAS = "reports/metricas_teste.csv"
DIFERENCAS = "reports/diferencas_teste.csv"
CAPTURA = "reports/captura.csv"
CALIBRACAO = "reports/calibracao.csv"
AUDITORIA = "reports/auditoria.csv"
IMPORTANCIA = "reports/importancia.csv"
ESTABILIDADE = "reports/estabilidade.csv"
POPULACAO = "reports/populacao_cortes.csv"
# Na ordem de publicação. Os completados já existem e só ganham a linha do teste.
COMPLETADOS = (ESTABILIDADE, POPULACAO)
NOVOS = (METRICAS, DIFERENCAS, CAPTURA, CALIBRACAO, AUDITORIA, IMPORTANCIA)
RELATORIOS = (*NOVOS, *COMPLETADOS)
AVALIAR, NOVA = ["avaliar-teste"], ["avaliar-teste", "--nova-avaliacao"]


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


def encurtar(ambiente: pytest.MonkeyPatch) -> None:
    """20 reamostragens em vez de 1.000 e uma permutação em vez de 5.

    O padrão do bootstrap entra no contexto e não muda.
    """
    ambiente.setattr(avaliacao_teste, "paired_bootstrap", partial(paired_bootstrap, n_boot=20))
    ambiente.setattr(
        avaliacao_teste,
        "permutation_importance",
        lambda *args, **kwargs: permutation_importance(*args, **{**kwargs, "n_repeats": 1}),
    )


@pytest.fixture(autouse=True)
def bootstrap_curto(monkeypatch: pytest.MonkeyPatch) -> None:
    encurtar(monkeypatch)


@pytest.fixture(scope="module")
def avaliado(pronto: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Saídas prontas mais uma primeira avaliação concluída."""
    pasta = tmp_path_factory.mktemp("avaliado")
    for sub in ("reports", "models"):
        shutil.copytree(pronto / sub, pasta / sub)
    with pytest.MonkeyPatch.context() as sessao:
        apontar(sessao, pasta)
        encurtar(sessao)
        assert main(AVALIAR) == 0
    return pasta


@pytest.fixture
def saida_avaliada(avaliado: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for sub in ("reports", "models"):
        shutil.copytree(avaliado / sub, tmp_path / sub)
    apontar(monkeypatch, tmp_path)
    return tmp_path


@dataclass
class Leitura:
    comando: str
    parametros: object
    registro: bytes | None


@pytest.fixture
def leituras() -> Iterator[list[Leitura]]:
    """Comandos SQL que citam alguma tabela além de `metadados_pipeline` e do catálogo."""
    anotadas: list[Leitura] = []

    def anotar(
        conn: object, cursor: object, comando: str, parametros: object, *outros: object
    ) -> None:
        tabelas = set(re.findall(r"\b(?:FROM|JOIN|TABLE|INTO|UPDATE)\s+(\w+)", comando, re.I))
        if tabelas - {"metadados_pipeline", "pg_catalog"}:
            registro = config.REPORTS_DIR / "teste_registro.json"
            conteudo = registro.read_bytes() if registro.exists() else None
            anotadas.append(Leitura(comando, parametros, conteudo))

    event.listen(Engine, "before_cursor_execute", anotar)
    yield anotadas
    event.remove(Engine, "before_cursor_execute", anotar)


def ler_registro(pasta: Path) -> list[dict]:
    return json.loads((pasta / REGISTRO).read_text(encoding="utf-8"))


def editar_registro(pasta: Path, editar: Callable[[dict], None]) -> bytes:
    """Muda a última entrada do registro e devolve os novos bytes do arquivo."""
    registro = ler_registro(pasta)
    editar(registro[-1])
    (pasta / REGISTRO).write_text(json.dumps(registro), encoding="utf-8")
    return (pasta / REGISTRO).read_bytes()


def numeros_do_teste(avaliado: Path) -> set[str]:
    """Textos dos valores e dos IC calculados com o teste, sem zeros à direita."""
    colunas = (
        *("valor", "diferenca", "ic_inf", "ic_sup", "captura", "precisao", "lift"),
        *("taxa_observada", "taxa_base", "recall_top20", "queda_media"),
    )
    numeros = {
        linha[coluna].rstrip("0")
        for arquivo in NOVOS
        for linha in ler_csv(avaliado / arquivo)
        for coluna in colunas
        if coluna in linha
    }
    numeros.add(ler_csv(avaliado / POPULACAO)[-1]["taxa_abandono"])
    # Valores redondos aparecem por acaso em qualquer texto.
    return {numero for numero in numeros if len(numero) >= 6}


def treinar_com_outra_logistica(monkeypatch: pytest.MonkeyPatch) -> None:
    """Refaz os modelos mudando só um parâmetro de um modelo de comparação."""
    original = modelos.build_logreg

    def outra(seed: int) -> object:
        pipeline = original(seed)
        pipeline.steps[-1] = ("modelo", LogisticRegression(max_iter=999, random_state=seed))
        return pipeline

    with monkeypatch.context() as alterado:
        alterado.setattr(modelos, "build_logreg", outra)
        assert main(["treinar"]) == 0


def test_treinar_so_le_treino_e_validacao(saida: Path, leituras: list[Leitura]) -> None:
    assert main(["treinar"]) == 0
    (leitura,) = leituras
    assert "base_modelo" in leitura.comando
    assert leitura.parametros == {"papeis": ["treino", "validacao"]}


# Primeira avaliação


def test_log_so_traz_o_numero_de_investidores(
    saida: Path, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level("DEBUG")
    assert main(AVALIAR) == 0
    assert capsys.readouterr().err == ""
    mensagens = [r.getMessage() for r in caplog.records if r.name.startswith("projeto_a")]
    texto = re.sub(r"impressão \w+", "", "\n".join(mensagens))
    assert re.findall(r"\d[\d.,]*", texto) == [ler_csv(saida / POPULACAO)[-1]["n_populacao"]]


def test_primeira_avaliacao_registra_antes_de_ler_o_teste(
    saida: Path, leituras: list[Leitura], capsys: pytest.CaptureFixture[str]
) -> None:
    antes = datetime.now(UTC) - timedelta(seconds=1)
    assert main(AVALIAR) == 0

    # A base é lida uma só vez, no papel `teste`, com a entrada incompleta já em disco. Depois
    # dela só vêm os atributos da auditoria e a contagem dos compradores sem cadastro.
    esperadas = ("FROM base_modelo", "FROM auditoria_cortes", "sem_cadastro")
    assert len(leituras) == len(esperadas)
    for leitura, trecho in zip(leituras, esperadas, strict=True):
        assert trecho in leitura.comando
        assert leitura.registro == leituras[0].registro
    assert leituras[0].parametros == {"papeis": ["teste"]}
    (no_momento,) = json.loads(leituras[0].registro)
    gravado = manifesto(saida)
    assert no_momento["contexto"] == gravado["contexto"]
    assert no_momento["impressao"] == gravado["impressao"]
    assert no_momento["modelo"] == gravado["contexto"]["escolhido"]
    assert (no_momento["metricas_referencia"], no_momento["sha256_metricas"]) == (None, None)
    assert antes <= datetime.fromisoformat(no_momento["data"]) <= datetime.now(UTC)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True, check=False
    ).stdout.strip()
    assert no_momento["commit"] == (commit or "desconhecido")
    validacao = {linha["modelo"]: linha for linha in ler_csv(saida / "reports/validacao.csv")}
    assert no_momento["validacao_referencia"] == [
        {
            "modelo": modelo,
            "cortes_de_treino": "2023-12-31;2024-06-30;2024-12-31",
            "n": int(validacao[modelo]["n"]),
        }
        | {
            coluna: float(validacao[modelo][coluna])
            for coluna in ("taxa_base", "pr_auc", "roc_auc", "brier", "captura_10")
        }
        for modelo in gravado["contexto"]["modelos"]
    ]

    # No sucesso, só os dois campos do teste mudam.
    (entrada,) = ler_registro(saida)
    assert entrada["sha256_metricas"] == sha256((saida / METRICAS).read_bytes()).hexdigest()
    assert entrada["metricas_referencia"] == [
        {"modelo": linha["modelo"], "metrica": linha["metrica"]}
        | {c: float(linha[c]) for c in ("valor", "ic_inf", "ic_sup")}
        | {"n_boot_validos": int(linha["n_boot_validos"])}
        for linha in ler_csv(saida / METRICAS)
    ]
    vazios = {"metricas_referencia": None, "sha256_metricas": None}
    assert entrada | vazios == no_momento
    assert capsys.readouterr().out.splitlines() == [
        str(saida / arquivo) for arquivo in (*RELATORIOS, REGISTRO)
    ]


@pytest.mark.parametrize("vencedor", ["recencia", "logistica", "hgb_31_0.05"])
def test_metricas_e_diferencas_nas_tres_vitorias(
    engine: Engine, saida: Path, monkeypatch: pytest.MonkeyPatch, vencedor: str
) -> None:
    medir, nomes = treino._medir, iter(CANDIDATOS)
    segundo = "hgb_31_0.05" if vencedor == "recencia" else vencedor

    def forcar(*args: object) -> dict[str, float]:
        nome = next(nomes, "")  # depois dos candidatos vêm as janelas da estabilidade
        return medir(*args) | {
            "pr_auc": {vencedor: 0.9, segundo: 0.9 - (vencedor != segundo) / 10}.get(nome, 0.5)
        }

    with monkeypatch.context() as forcado:
        forcado.setattr(treino, "_medir", forcar)
        # Com `wraps`, o nome e os padrões da função, que entram no contexto, continuam os mesmos.
        sempre = wraps(treino.needs_recalibration)(lambda tabela: True)
        forcado.setattr(treino, "needs_recalibration", sempre)
        assert main(["treinar"]) == 0
    contexto = manifesto(saida)["contexto"]
    assert (contexto["escolhido"], contexto["concorrente"]) == (vencedor, segundo)
    assert contexto["modelos"][vencedor]["calibrador"] is not None
    hgb = next(nome for nome in contexto["modelos"] if nome.startswith("hgb_"))

    assert main(AVALIAR) == 0

    with engine.connect() as conn:
        teste = variaveis.ler_base(conn, ["teste"])
    salvo = joblib.load(saida / "models/modelos.joblib")
    X, y = teste[list(FEATURES)], teste["alvo"]
    esperado = {}
    for nome, modelo in salvo["modelos"].items():
        prob = modelo.predict_proba(X)[:, 1]
        escore = X["dias_desde_ultima_compra"] if nome == "recencia" else prob
        final = salvo["calibrado"].predict_proba(X)[:, 1] if nome == vencedor else prob
        esperado[nome, "pr_auc"] = average_precision_score(y, escore)
        esperado[nome, "roc_auc"] = roc_auc_score(y, escore)
        esperado[nome, "brier"] = brier_score_loss(y, final)

    metricas = ler_csv(saida / METRICAS)
    assert [(linha["modelo"], linha["metrica"]) for linha in metricas] == list(esperado)
    assert len(metricas) == 9
    for linha in metricas:
        valor = esperado[linha["modelo"], linha["metrica"]]
        assert linha["valor"] == f"{valor:.6f}"
        assert float(linha["ic_inf"]) < valor < float(linha["ic_sup"])

    pares = [("logistica", "recencia"), (hgb, "recencia"), (hgb, "logistica")]
    diferencas = ler_csv(saida / DIFERENCAS)
    assert [(linha["par"], linha["metrica"]) for linha in diferencas] == [
        (f"{a} - {b}", metrica) for metrica in ("pr_auc", "roc_auc", "brier") for a, b in pares
    ]
    for linha, (a, b) in zip(diferencas, pares * 3, strict=True):
        diferenca = esperado[a, linha["metrica"]] - esperado[b, linha["metrica"]]
        assert float(linha["diferenca"]) == pytest.approx(diferenca, abs=1e-6)
        assert linha["principal"] == str((a, b) == (segundo, "recencia"))
        fora = float(linha["ic_inf"]) > 0 or float(linha["ic_sup"]) < 0
        assert linha["ic_exclui_zero"] == str(fora)
    assert ler_registro(saida)[0]["modelo"] == vencedor

    # A auditoria e a importância também são do escolhido: somando os grupos de gênero, voltam a
    # probabilidade média e a captura dele no corte inteiro. A recência só usa uma variável.
    genero = pd.read_csv(saida / AUDITORIA).query("dimensao == 'genero'")
    assert genero["n"].sum() == len(X)
    calibracao = pd.read_csv(saida / CALIBRACAO).set_index(["modelo", "bin"])
    captura = pd.read_csv(saida / CAPTURA).set_index(["modelo", "k"])
    assert np.average(genero["prob_media"], weights=genero["n"]) == pytest.approx(
        calibracao.loc[(vencedor, "todos"), "prob_media"], abs=2e-6
    )
    assert np.average(genero["recall_top20"], weights=genero["positivos"]) == pytest.approx(
        captura.loc[(vencedor, 0.20), "captura"], abs=2e-6
    )
    quedas = pd.read_csv(saida / IMPORTANCIA)["queda_media"]
    assert (quedas != 0).sum() == 1 if vencedor == "recencia" else (quedas != 0).sum() > 1

    # O escolhido, recalibrado, também é o da estabilidade; a recência vencedora não se repete.
    conferir_estabilidade(saida, list(dict.fromkeys(["recencia", vencedor])), calibrado=vencedor)
    prevista = np.mean(
        (salvo["calibrado"] if vencedor == "recencia" else salvo["modelos"]["recencia"])
        .predict_proba(X)[:, 1]
    )  # fmt: skip
    geral = next(linha for linha in ler_csv(saida / CALIBRACAO) if linha["bin"] == "todos")
    assert (geral["modelo"], geral["prob_media"]) == ("recencia", f"{prevista:.6f}")


# Captura, calibração, estabilidade e população


@pytest.fixture
def pontuado(engine: Engine, avaliado: Path) -> tuple[pd.DataFrame, dict[str, dict]]:
    """Linhas do teste e, por modelo, `escore` e `prob` calculados de novo aqui."""
    with engine.connect() as conn:
        teste = variaveis.ler_base(conn, ["teste"])
    salvo = joblib.load(avaliado / "models/modelos.joblib")
    X = teste[list(FEATURES)]
    por_modelo = {}
    for nome, modelo in salvo["modelos"].items():
        prob = modelo.predict_proba(X)[:, 1]
        escore = X["dias_desde_ultima_compra"].to_numpy() if nome == "recencia" else prob
        if salvo["calibrado"] and nome == manifesto(avaliado)["contexto"]["escolhido"]:
            prob = salvo["calibrado"].predict_proba(X)[:, 1]
        por_modelo[nome] = {"escore": escore, "prob": prob}
    return teste, por_modelo


def test_captura_dos_tres_modelos(
    avaliado: Path, pontuado: tuple[pd.DataFrame, dict[str, dict]]
) -> None:
    teste, por_modelo = pontuado
    n, positivos = len(teste), int(teste["alvo"].sum())
    linhas = ler_csv(avaliado / CAPTURA)
    assert list(linhas[0]) == [
        "modelo", "k", "n_contatados", "positivos_capturados", "captura", "precisao",
        "lift", "teto",
    ]  # fmt: skip
    assert [(linha["modelo"], float(linha["k"])) for linha in linhas] == [
        (modelo, k) for modelo in por_modelo for k in (0.05, 0.10, 0.20, 0.30)
    ]
    for linha in linhas:
        # Maior escore primeiro; no empate, o menor bucket do código.
        fila = sorted(
            zip(
                -por_modelo[linha["modelo"]]["escore"],
                teste["codigo_investidor"].map(bucket),
                teste["alvo"],
                strict=True,
            ),
            key=lambda pessoa: pessoa[:2],
        )
        contatados = math.ceil(float(linha["k"]) * n)
        capturados = sum(alvo for _, _, alvo in fila[:contatados])
        assert int(linha["n_contatados"]) == contatados
        assert int(linha["positivos_capturados"]) == capturados
        taxas = {
            "captura": capturados / positivos,
            "precisao": capturados / contatados,
            "lift": capturados / contatados / (positivos / n),
            "teto": min(1, contatados / positivos),
        }
        assert {c: linha[c] for c in taxas} == {c: f"{v:.6f}" for c, v in taxas.items()}


def test_empate_na_captura_segue_o_bucket_do_codigo(
    engine: Engine, saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = variaveis.ler_base
    monkeypatch.setattr(
        variaveis,
        "ler_base",
        lambda conn, papeis: original(conn, papeis).assign(dias_desde_ultima_compra=100.0),
    )
    assert main(AVALIAR) == 0
    with engine.connect() as conn:
        teste = original(conn, ["teste"])
    fila = teste["alvo"].iloc[np.argsort(teste["codigo_investidor"].map(bucket), kind="stable")]
    da_recencia = [linha for linha in ler_csv(saida / CAPTURA) if linha["modelo"] == "recencia"]
    assert [int(linha["positivos_capturados"]) for linha in da_recencia] == [
        fila.head(int(linha["n_contatados"])).sum() for linha in da_recencia
    ]


def test_calibracao_tem_dez_faixas_e_o_brier_geral(
    avaliado: Path, pontuado: tuple[pd.DataFrame, dict[str, dict]]
) -> None:
    teste, por_modelo = pontuado
    linhas = ler_csv(avaliado / CALIBRACAO)
    assert list(linhas[0]) == [
        "modelo", "bin", "suprimido", "n", "prob_media", "taxa_observada", "diferenca", "brier",
    ]  # fmt: skip
    faixas = [*map(str, range(1, 11)), "todos"]
    assert [(linha["modelo"], linha["bin"]) for linha in linhas] == [
        (modelo, faixa) for modelo in por_modelo for faixa in faixas
    ]
    brier = {
        linha["modelo"]: linha["valor"]
        for linha in ler_csv(avaliado / METRICAS)
        if linha["metrica"] == "brier"
    }
    for i, linha in enumerate(linhas):
        prob = por_modelo[linha["modelo"]]["prob"]
        ordem = np.argsort(prob, kind="stable")
        parte = ordem if linha["bin"] == "todos" else np.array_split(ordem, 10)[i % 11]
        prevista, observada = prob[parte].mean(), teste["alvo"].to_numpy()[parte].mean()
        assert (linha["suprimido"], linha["n"]) == ("False", str(len(parte)))
        assert linha["prob_media"] == f"{prevista:.6f}"
        assert linha["taxa_observada"] == f"{observada:.6f}"
        assert float(linha["diferenca"]) == pytest.approx(prevista - observada, abs=1e-6)
        assert linha["brier"] == (brier[linha["modelo"]] if linha["bin"] == "todos" else "")


def usar_recorte(monkeypatch: pytest.MonkeyPatch, quantidade: int) -> None:
    """Faz o corte de teste ter só `quantidade` investidores."""
    original = variaveis.ler_base

    def recortar(conn: Connection, papeis: list[str]) -> pd.DataFrame:
        base = original(conn, papeis)
        return base.head(quantidade) if papeis == ["teste"] else base

    monkeypatch.setattr(variaveis, "ler_base", recortar)


def test_decil_com_99_investidores_sai_sem_taxas(
    saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    usar_recorte(monkeypatch, 999)
    calculadas = []

    def espiar(*args: object, **kwargs: object) -> pd.DataFrame:
        calculadas.append(calibration_table(*args, **kwargs))
        return calculadas[-1]

    monkeypatch.setattr(avaliacao_teste, "calibration_table", espiar)
    assert main(AVALIAR) == 0
    linhas = ler_csv(saida / CALIBRACAO)
    taxas = ("prob_media", "taxa_observada", "diferenca")
    for linha in linhas:
        pequeno = linha["bin"] == "10"
        esperado = {"10": "99", "todos": "999"}.get(linha["bin"], "100")
        assert (linha["n"], linha["suprimido"]) == (esperado, str(pequeno))
        assert [linha[c] == "" for c in taxas] == [pequeno] * 3
    # A tabela calculada continua inteira: só a exportação omite.
    assert len(calculadas) == 6
    assert all(tabela.notna().all(axis=None) for tabela in calculadas)


def test_corte_com_99_investidores_sai_sem_taxas_na_calibracao() -> None:
    tabela = avaliacao_teste.medir_calibracao(np.arange(99) % 2, {"m": np.linspace(0, 1, 99)})
    assert tabela["n"].tolist() == [10] * 9 + [9, 99]
    assert tabela["suprimido"].all()
    taxas = ["prob_media", "taxa_observada", "diferenca", "brier"]
    assert tabela[taxas].isna().all(axis=None)


def test_estabilidade_ganha_o_teste_sem_mudar_as_outras_linhas(
    pronto: Path, avaliado: Path
) -> None:
    contexto = manifesto(avaliado)["contexto"]
    escolhido = contexto["escolhido"]
    assert escolhido != "recencia"
    recalibrado = contexto["modelos"][escolhido]["calibrador"] is not None
    antes = (pronto / ESTABILIDADE).read_text("utf-8")
    depois = (avaliado / ESTABILIDADE).read_text("utf-8")
    assert depois.startswith(antes)
    conferir_estabilidade(avaliado, ["recencia", escolhido], escolhido if recalibrado else None)


def conferir_estabilidade(pasta: Path, modelos: list[str], calibrado: str | None) -> None:
    """Uma linha do teste por modelo, com os números dos outros relatórios."""
    linhas = [linha for linha in ler_csv(pasta / ESTABILIDADE) if linha["papel"] == "teste"]
    assert [linha["modelo"] for linha in linhas] == modelos
    metricas = {(li["modelo"], li["metrica"]): li["valor"] for li in ler_csv(pasta / METRICAS)}
    captura = {(li["modelo"], float(li["k"])): li for li in ler_csv(pasta / CAPTURA)}
    populacao = ler_csv(pasta / POPULACAO)[-1]
    for linha in linhas:
        modelo = linha["modelo"]
        assert linha["corte"] == "2025-12-31"
        assert linha["cortes_de_treino"] == "2023-12-31;2024-06-30;2024-12-31"
        assert linha["n"] == populacao["n_populacao"]
        assert f"{float(linha['taxa_base']):.4f}" == f"{float(populacao['taxa_abandono']):.4f}"
        for metrica in ("pr_auc", "roc_auc", "brier"):
            assert linha[metrica] == metricas[modelo, metrica]
        assert linha["captura_10"] == captura[modelo, 0.10]["captura"]
        assert linha["calibrado"] == str(modelo == calibrado)
    chaves = [(linha["corte"], linha["modelo"]) for linha in ler_csv(pasta / ESTABILIDADE)]
    assert len(chaves) == len(set(chaves))


def test_desvio_no_teste_e_publicado_sem_novo_ajuste(
    saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Na validação nenhuma faixa passa de 0,05: o modelo fica sem calibrador.
    prob = np.repeat(np.linspace(0.1, 0.55, 10), 1000)
    validacao = np.concatenate([np.arange(1000) < round(1000 * p + 40) for p in prob[::1000]])
    assert not treino.needs_recalibration(calibration_table(validacao.astype(int), prob))
    # No teste o desvio é de 0,08, acima do limite, e sai como está.
    no_teste = np.concatenate([np.arange(1000) < round(1000 * p + 80) for p in prob[::1000]])
    publicada = avaliacao_teste.medir_calibracao(no_teste.astype(int), {"m": prob})
    assert publicada["diferenca"].round(6).tolist() == [-0.08] * 11

    # O comando não ajusta nada, mesmo com os alvos do teste longe do previsto.
    original = variaveis.ler_base

    def trocar_alvos(conn: Connection, papeis: list[str]) -> pd.DataFrame:
        base = original(conn, papeis)
        return base.assign(alvo=(np.arange(len(base)) % 10 != 0).astype(int))

    def proibido(*args: object, **kwargs: object) -> None:
        raise AssertionError("o teste não pode ajustar nem decidir nada")

    monkeypatch.setattr(variaveis, "ler_base", trocar_alvos)
    for classe in (CalibratedClassifierCV, LogisticRegression, HistGradientBoostingClassifier):
        monkeypatch.setattr(classe, "fit", proibido)
    monkeypatch.setattr(treino, "ajustar", proibido)
    decidir = wraps(treino.needs_recalibration)(proibido)  # o contexto guarda a assinatura
    monkeypatch.setattr(treino, "needs_recalibration", decidir)
    assert main(AVALIAR) == 0
    desvios = [abs(float(linha["diferenca"])) for linha in ler_csv(saida / CALIBRACAO)]
    assert max(desvios) > 0.05


@pytest.mark.parametrize(("n", "n_sem_cadastro"), [(99, 100), (100, 99)])
def test_populacao_do_teste_so_e_avaliada_no_sucesso(
    saida: Path, monkeypatch: pytest.MonkeyPatch, n: int, n_sem_cadastro: int
) -> None:
    antes = ler_csv(saida / POPULACAO)
    assert (antes[-1]["papel"], antes[-1]["estado_alvo"]) == ("teste", "pendente")
    corte = date(2025, 12, 31)
    usar_recorte(monkeypatch, n)
    monkeypatch.setattr(
        variaveis,
        "_compradores_fora",
        lambda conn, papeis: {
            (corte, "sem_cadastro"): (n_sem_cadastro, 40),
            (corte, "pj"): (3, None),
        },
    )
    assert main(AVALIAR) == 0
    *outras, teste = ler_csv(saida / POPULACAO)
    assert outras == antes[:-1]
    assert teste["estado_alvo"] == "avaliado"
    assert (teste["n_populacao"], teste["n_sem_cadastro"]) == (str(n), str(n_sem_cadastro))
    assert (teste["suprimido_pf"], teste["suprimido_sem_cadastro"]) == (
        str(n < 100),
        str(n_sem_cadastro < 100),
    )
    assert [teste[c] == "" for c in ("abandonos", "taxa_abandono")] == [n < 100] * 2
    assert teste["taxa_abandono_sem_cadastro"] == ("0.4" if n_sem_cadastro == 100 else "")


def test_populacao_do_teste_bate_com_a_base(
    pronto: Path, avaliado: Path, pontuado: tuple[pd.DataFrame, dict[str, dict]]
) -> None:
    alvo = pontuado[0]["alvo"]
    *outras, teste = ler_csv(avaliado / POPULACAO)
    *antes, pendente = ler_csv(pronto / POPULACAO)
    assert outras == antes
    assert (pendente["estado_alvo"], pendente["abandonos"]) == ("pendente", "")
    assert teste["estado_alvo"] == "avaliado"
    assert (teste["n_populacao"], teste["abandonos"]) == (str(len(alvo)), str(alvo.sum()))
    assert float(teste["taxa_abandono"]) == round(alvo.mean(), 4)


# Auditoria e importância


def test_auditoria_por_genero_idade_e_regiao(
    engine: Engine, avaliado: Path, pontuado: tuple[pd.DataFrame, dict[str, dict]]
) -> None:
    teste, por_modelo = pontuado
    do_escolhido = por_modelo[manifesto(avaliado)["contexto"]["escolhido"]]
    with engine.connect() as conn:
        atributos = pd.read_sql(
            text("SELECT * FROM auditoria_cortes WHERE corte = '2025-12-31'"), conn
        )
    dados = teste[["codigo_investidor", "alvo"]].assign(**do_escolhido)
    dados["bucket"] = dados["codigo_investidor"].map(bucket)
    # O top 20% é do corte inteiro, não de cada grupo.
    fila = dados.sort_values(["escore", "bucket"], ascending=[False, True]).index
    dados["topo"] = dados.index.isin(fila[: math.ceil(0.20 * len(dados))])
    recall_global = dados.loc[dados["alvo"] == 1, "topo"].mean()
    dados = dados.merge(atributos, on="codigo_investidor", how="left")

    linhas = ler_csv(avaliado / AUDITORIA)
    assert list(linhas[0]) == [
        "dimensao", "grupo", "suprimido", "n", "positivos", "taxa_base", "prob_media",
        "diferenca", "pr_auc", "recall_top20", "taxa_selecao_top20", "relevante",
    ]  # fmt: skip
    chaves = [(linha["dimensao"], linha["grupo"]) for linha in linhas]
    assert chaves == [
        (dimensao, grupo)
        for dimensao in ("genero", "faixa_etaria", "regiao")
        for grupo in sorted(dados[dimensao].dropna().unique())
    ]
    por_grupo = dict(zip(chaves, linhas, strict=True))
    for dimensao in ("genero", "faixa_etaria"):
        for grupo, parte in dados.groupby(dimensao):
            linha = por_grupo[dimensao, grupo]
            abandonos = parte[parte["alvo"] == 1]
            diferenca = parte["prob"].mean() - parte["alvo"].mean()
            recall = abandonos["topo"].mean()
            assert (linha["suprimido"], linha["n"]) == ("False", str(len(parte)))
            assert linha["positivos"] == str(len(abandonos))
            taxas = {
                "taxa_base": parte["alvo"].mean(),
                "prob_media": parte["prob"].mean(),
                "diferenca": diferenca,
                "pr_auc": average_precision_score(parte["alvo"], parte["escore"]),
                "recall_top20": recall,
                "taxa_selecao_top20": parte["topo"].mean(),
            }
            assert {c: float(linha[c]) for c in taxas} == pytest.approx(taxas, abs=1e-6)
            relevante = abs(diferenca) > 0.05 or abs(recall - recall_global) > 0.05
            assert linha["relevante"] == str(relevante)

    # Um grupo pequeno sai só com o nome, e as outras regiões não deixam recalcular o dele.
    contagem = dados["regiao"].value_counts()
    pequenas = set(contagem[contagem < 100].index)
    assert len(pequenas) == 1
    for grupo, n in contagem.items():
        linha = por_grupo["regiao", grupo]
        valores = {c: v for c, v in linha.items() if c not in ("dimensao", "grupo", "suprimido")}
        assert linha["suprimido"] == str(grupo in pequenas)
        if grupo in pequenas:
            assert set(valores.values()) == {""}
        else:
            assert (valores["n"], valores["positivos"]) == (str(n), "")


def test_auditoria_da_recencia_sem_calibrador_ordena_pelos_dias(
    engine: Engine, saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    medir, nomes = treino._medir, iter(CANDIDATOS)

    def forcar(*args: object) -> dict[str, float]:
        return medir(*args) | ({"pr_auc": 0.99} if next(nomes, "") == "recencia" else {})

    with monkeypatch.context() as forcado:
        forcado.setattr(treino, "_medir", forcar)
        nunca = wraps(treino.needs_recalibration)(lambda tabela: False)
        forcado.setattr(treino, "needs_recalibration", nunca)
        assert main(["treinar"]) == 0
    contexto = manifesto(saida)["contexto"]
    assert contexto["escolhido"] == "recencia"
    assert contexto["modelos"]["recencia"]["calibrador"] is None

    assert main(AVALIAR) == 0
    with engine.connect() as conn:
        genero = text("SELECT codigo_investidor, genero FROM auditoria_cortes WHERE corte = :c")
        dados = variaveis.ler_base(conn, ["teste"]).merge(
            pd.read_sql(genero, conn, params={"c": "2025-12-31"}), on="codigo_investidor"
        )
    publicado = pd.read_csv(saida / AUDITORIA).query("dimensao == 'genero'").set_index("grupo")
    for grupo, parte in dados.groupby("genero"):
        # A probabilidade isotônica empata dias diferentes e daria outro valor.
        esperado = average_precision_score(parte["alvo"], parte["dias_desde_ultima_compra"])
        assert publicado.loc[grupo, "pr_auc"] == pytest.approx(esperado, abs=1e-6)


def test_top_20_da_auditoria_segue_o_ranking_e_nao_a_probabilidade(
    engine: Engine, pontuado: tuple[pd.DataFrame, dict[str, dict]]
) -> None:
    teste = pontuado[0]
    n = len(teste)
    ordem = np.random.default_rng(0).permutation(n).astype(float)
    with engine.connect() as conn:
        tabela = avaliacao_teste.auditar(conn, teste, ordem, np.full(n, 0.5), np.zeros(n))
        genero = text("SELECT codigo_investidor, genero FROM auditoria_cortes WHERE corte = :c")
        generos = pd.read_sql(genero, conn, params={"c": "2025-12-31"})
    dados = teste.assign(topo=ordem >= n - math.ceil(0.20 * n)).merge(
        generos, on="codigo_investidor"
    )
    publicado = tabela.query("dimensao == 'genero'").set_index("grupo")
    for grupo, parte in dados.groupby("genero"):
        recall = parte.loc[parte["alvo"] == 1, "topo"].mean()
        assert publicado.loc[grupo, "recall_top20"] == pytest.approx(recall)
        assert publicado.loc[grupo, "taxa_selecao_top20"] == pytest.approx(parte["topo"].mean())


def test_atributos_da_auditoria_nao_chegam_ao_modelo(
    saida: Path, leituras: list[Leitura], monkeypatch: pytest.MonkeyPatch
) -> None:
    chamadas = []

    def espionar(classe: type, metodo: str) -> None:
        original = getattr(classe, metodo)

        @wraps(original)  # o scorer confere o nome do método
        def espiao(self: object, X: pd.DataFrame) -> np.ndarray:
            auditou = any("auditoria_cortes" in leitura.comando for leitura in leituras)
            chamadas.append((auditou, list(X.columns)))
            return original(self, X)

        monkeypatch.setattr(classe, metodo, espiao)

    for classe in (Recencia, Pipeline):
        espionar(classe, "predict_proba")
        espionar(classe, "decision_function")
    espionar(CalibratedClassifierCV, "predict_proba")
    assert main(AVALIAR) == 0
    assert all(colunas == list(FEATURES) for _, colunas in chamadas)
    # Os três modelos pontuam antes da consulta. Depois só vem a importância: o ponto de partida
    # e uma permutação de cada variável.
    assert len([auditou for auditou, _ in chamadas if not auditou]) >= 3
    assert len([auditou for auditou, _ in chamadas if auditou]) == 1 + len(FEATURES)


def test_importancia_lista_as_21_variaveis_do_escolhido_em_ordem(
    avaliado: Path, pontuado: tuple[pd.DataFrame, dict[str, dict]]
) -> None:
    linhas = ler_csv(avaliado / IMPORTANCIA)
    assert list(linhas[0]) == ["variavel", "queda_media", "queda_desvio"]
    assert len(linhas) == 21
    assert {linha["variavel"] for linha in linhas} == set(FEATURES)
    quedas = [float(linha["queda_media"]) for linha in linhas]
    assert quedas == sorted(quedas, reverse=True)
    escolhido = manifesto(avaliado)["contexto"]["escolhido"]
    modelo = joblib.load(avaliado / "models/modelos.joblib")["modelos"][escolhido]
    do_escolhido = avaliacao_teste.medir_importancia(modelo, pontuado[0])
    assert quedas == pytest.approx(do_escolhido["queda_media"].tolist(), abs=1e-6)


def test_importancia_mede_a_queda_do_pr_auc(
    avaliado: Path, pontuado: tuple[pd.DataFrame, dict[str, dict]], monkeypatch: pytest.MonkeyPatch
) -> None:
    calculadas = []

    def espiar(*args: object, **kwargs: object) -> Bunch:
        calculadas.append(permutation_importance(*args, **kwargs))
        return calculadas[-1]

    monkeypatch.setattr(avaliacao_teste, "permutation_importance", espiar)
    teste, por_modelo = pontuado
    recencia = joblib.load(avaliado / "models/modelos.joblib")["modelos"]["recencia"]
    tabela = avaliacao_teste.medir_importancia(recencia, teste).set_index("variavel")
    # A recência só olha uma variável: sem ela, o PR-AUC cai para perto da taxa base.
    pr_auc = average_precision_score(teste["alvo"], por_modelo["recencia"]["escore"])
    queda = tabela["queda_media"].pop("dias_desde_ultima_compra")
    assert queda == pytest.approx(pr_auc - teste["alvo"].mean(), abs=0.03)
    assert tabela.index[0] == "dias_desde_ultima_compra"
    assert (tabela.iloc[1:] == 0).all(axis=None)
    assert calculadas[0].importances.shape == (21, 5)


@pytest.mark.parametrize(("n", "usadas"), [(50_000, 50_000), (50_001, 50_000), (100_000, 50_000)])
def test_importancia_usa_ate_50_mil_linhas(
    pontuado: tuple[pd.DataFrame, dict[str, dict]],
    monkeypatch: pytest.MonkeyPatch,
    n: int,
    usadas: int,
) -> None:
    entradas = []

    def anotar(modelo: object, X: pd.DataFrame, y: np.ndarray, **kwargs: object) -> Bunch:
        entradas.append((X, y))
        zeros = np.zeros(X.shape[1])
        return Bunch(importances_mean=zeros, importances_std=zeros)

    monkeypatch.setattr(avaliacao_teste, "permutation_importance", anotar)
    teste = pontuado[0]
    grande = teste.iloc[np.arange(n) % len(teste)].reset_index(drop=True)
    for _ in range(2):
        avaliacao_teste.medir_importancia(Recencia(), grande)
    (X, y), (repetido, _) = entradas
    assert len(X) == len(y) == usadas
    # Sorteadas do corte inteiro, não tiradas de uma ponta.
    assert (X.index < n / 2).mean() == pytest.approx(0.5, abs=0.02)
    assert X.index.is_unique
    assert np.array_equal(y, grande.loc[X.index, "alvo"])
    assert X.index.equals(repetido.index)


# Repetição e nova avaliação


def test_repetir_da_os_mesmos_arquivos_e_nao_toca_o_registro(
    saida_avaliada: Path, leituras: list[Leitura]
) -> None:
    antes, gravado_em = foto(saida_avaliada), (saida_avaliada / REGISTRO).stat().st_mtime_ns
    for arquivo in NOVOS:
        (saida_avaliada / arquivo).unlink()
    assert main(AVALIAR) == 0
    # Inclui `estabilidade.csv`, que já tinha as linhas do teste.
    assert foto(saida_avaliada) == antes
    assert (saida_avaliada / REGISTRO).stat().st_mtime_ns == gravado_em
    assert len([leitura for leitura in leituras if "base_modelo" in leitura.comando]) == 1


@pytest.mark.parametrize("conjunto", ["validacao_referencia", "metricas_referencia"])
@pytest.mark.parametrize("desvio", [0.0001, -0.0001, 0.0002, -0.0002])
def test_variacao_numerica_so_diverge_acima_da_tolerancia(
    pronto: Path,
    saida_avaliada: Path,
    leituras: list[Leitura],
    capsys: pytest.CaptureFixture[str],
    conjunto: str,
    desvio: float,
) -> None:
    coluna = "pr_auc" if conjunto == "validacao_referencia" else "ic_sup"

    def deslocar(entrada: dict) -> None:
        entrada[conjunto][1][coluna] = round(entrada[conjunto][1][coluna] + desvio, 6)

    registro = editar_registro(saida_avaliada, deslocar)
    originais = foto(saida_avaliada)
    for arquivo in NOVOS:
        (saida_avaliada / arquivo).write_bytes(b"anterior")
    for arquivo in COMPLETADOS:  # sem a linha do teste e com ela pendente
        shutil.copy(pronto / arquivo, saida_avaliada / arquivo)
    anteriores = foto(saida_avaliada)

    dentro = abs(desvio) <= 0.0001
    assert main(AVALIAR) == (0 if dentro else 1)

    assert (saida_avaliada / REGISTRO).read_bytes() == registro
    assert foto(saida_avaliada) == (originais if dentro else anteriores)
    if not dentro:
        erro = capsys.readouterr().err
        assert f"{coluna} de " in erro
        # Divergência na validação é percebida antes de ler o teste.
        da_base = [leitura for leitura in leituras if "base_modelo" in leitura.comando]
        assert len(da_base) == (0 if conjunto == "validacao_referencia" else 1)
        assert da_base or not leituras


def test_nova_avaliacao_acrescenta_entrada_com_o_mesmo_contexto(
    saida_avaliada: Path, leituras: list[Leitura], monkeypatch: pytest.MonkeyPatch
) -> None:
    (original,) = ler_registro(saida_avaliada)
    monkeypatch.setattr(avaliacao_teste, "_commit", lambda: "outro")
    assert main(NOVA) == 0
    primeira, segunda = ler_registro(saida_avaliada)
    assert primeira == original
    assert segunda | {"data": original["data"], "commit": original["commit"]} == original
    assert segunda["commit"] == "outro"
    assert [e["sha256_metricas"] is None for e in json.loads(leituras[0].registro)] == [False, True]


def test_mudar_so_um_modelo_de_comparacao_exige_nova_entrada(
    saida_avaliada: Path,
    leituras: list[Leitura],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    antes = manifesto(saida_avaliada)
    treinar_com_outra_logistica(monkeypatch)
    leituras.clear()
    depois = manifesto(saida_avaliada)
    assert antes["contexto"]["escolhido"] == depois["contexto"]["escolhido"] != "logistica"
    assert antes["contexto"]["pipeline"] == depois["contexto"]["pipeline"]
    assert antes["impressao"] != depois["impressao"]

    arquivos = foto(saida_avaliada)
    assert main(AVALIAR) == 1
    assert "--nova-avaliacao" in capsys.readouterr().err
    assert foto(saida_avaliada) == arquivos
    assert leituras == []

    assert main(NOVA) == 0
    assert [entrada["impressao"] for entrada in ler_registro(saida_avaliada)] == [
        antes["impressao"],
        depois["impressao"],
    ]
    assert all(entrada["sha256_metricas"] for entrada in ler_registro(saida_avaliada))


def test_revisao_so_nas_operacoes_do_teste_exige_nova_entrada(
    engine: Engine,
    pronto: Path,
    saida_avaliada: Path,
    leituras: list[Leitura],
    capsys: pytest.CaptureFixture[str],
) -> None:
    antes = manifesto(saida_avaliada)
    validacao = ler_csv(saida_avaliada / "reports/validacao.csv")
    operacoes, cadastro = cenario_volumoso()
    # Depois do corte de 2025-12-31: só o alvo do teste enxerga estas compras.
    operacoes["2026"] += [operacao(c, "15/03/2026") for c in codigos_na_amostra(300)]
    gravar_lote(config.RAW_DIR, operacoes, cadastro)
    try:
        for comando in ("carregar", "variaveis", "treinar"):
            assert main([comando]) == 0
        depois = manifesto(saida_avaliada)
        arquivos = foto(saida_avaliada)
        leituras.clear()
        assert main(AVALIAR) == 1
    finally:
        with pytest.MonkeyPatch.context() as original:
            original.setattr(config, "RAW_DIR", pronto / "raw")
            assert main(["carregar"]) == 0
            assert main(["variaveis"]) == 0

    # Mesmo escolhido, mesmas métricas de validação e mesmo código; só o arquivo de 2026 mudou.
    sem_impressao = [linha | {"impressao": ""} for linha in validacao]
    refeita = ler_csv(saida_avaliada / "reports/validacao.csv")
    assert [linha | {"impressao": ""} for linha in refeita] == sem_impressao
    mudancas = [
        chave for chave, valor in depois["contexto"].items() if valor != antes["contexto"][chave]
    ]
    assert mudancas == ["dados"]
    assert depois["impressao"] != antes["impressao"]
    assert "--nova-avaliacao" in capsys.readouterr().err
    assert not [leitura for leitura in leituras if leitura.parametros == {"papeis": ["teste"]}]
    assert json.loads(arquivos[REGISTRO]) == ler_registro(saida_avaliada)
    assert (saida_avaliada / METRICAS).read_bytes() == arquivos[METRICAS]


# Falhas e retomada


def _alterar_metadados(engine: Engine) -> None:
    with engine.begin() as conn:
        # Carga e base refeitas juntas, com outro lote: cada uma é válida, mas é outra.
        conn.execute(
            text(
                "UPDATE metadados_pipeline SET conteudo = CASE etapa"
                " WHEN 'carga' THEN jsonb_set(conteudo, '{pct}', '20')"
                " ELSE jsonb_set(conteudo, '{carga,pct}', '20') END"
            )
        )


@pytest.mark.parametrize(
    ("etapa", "publicou"),
    [
        ("ler_base", False),
        ("teste_vazio", False),
        ("diferencas", False),
        ("metadados", False),
        ("gravar_tabela", False),
        ("completar_populacao_teste", False),
        ("concluir_registro", True),
    ],
)
def test_falha_depois_do_registro_pode_ser_retomada(
    engine: Engine,
    avaliado: Path,
    saida: Path,
    metadados: dict[str, dict],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    etapa: str,
    publicou: bool,
) -> None:
    caplog.set_level("DEBUG")
    antes = foto(saida)

    def falhar(*args: object) -> None:
        raise OSError("disco cheio")

    with monkeypatch.context() as falha:
        if etapa == "ler_base":
            falha.setattr(variaveis, "ler_base", falhar)
        elif etapa == "teste_vazio":
            falha.setattr(variaveis, "ler_base", lambda conn, papeis: pd.DataFrame())
        elif etapa == "metadados":
            comparar = avaliacao_teste.comparar_modelos

            def alterar(*args: object) -> dict[str, pd.DataFrame]:
                _alterar_metadados(engine)
                return comparar(*args)

            falha.setattr(avaliacao_teste, "comparar_modelos", alterar)
        elif etapa == "gravar_tabela":
            # A primeira tabela já está na pasta temporária quando a segunda falha.
            gravar, chamadas = avaliacao_teste.gravar_tabela, []

            def segunda(tabela: pd.DataFrame, caminho: Path) -> None:
                chamadas.append(caminho)
                gravar(tabela, caminho) if len(chamadas) == 1 else falhar()

            falha.setattr(avaliacao_teste, "gravar_tabela", segunda)
        elif etapa == "completar_populacao_teste":
            falha.setattr(variaveis, etapa, falhar)
        else:
            falha.setattr(avaliacao_teste, etapa, falhar)
        assert main(AVALIAR) == 1

    # A entrada existe, incompleta, e nenhum número do teste escapou.
    (incompleta,) = ler_registro(saida)
    assert (incompleta["metricas_referencia"], incompleta["sha256_metricas"]) == (None, None)
    escrito = capsys.readouterr()
    visivel = escrito.out + escrito.err + caplog.text + (saida / REGISTRO).read_text("utf-8")
    assert [numero for numero in numeros_do_teste(avaliado) if numero in visivel] == []
    assert set(foto(saida)) == {*antes, REGISTRO, *(RELATORIOS if publicou else ())}
    intactos = set(antes) - set(RELATORIOS if publicou else ())
    assert {nome: foto(saida)[nome] for nome in intactos} == {n: antes[n] for n in intactos}

    if etapa == "metadados":
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE metadados_pipeline SET conteudo = CAST(:c AS jsonb) WHERE etapa = :e"),
                [{"e": e, "c": json.dumps(c)} for e, c in metadados.items()],
            )
    monkeypatch.setattr(avaliacao_teste, "_commit", lambda: "outro")
    assert main(AVALIAR) == 0
    (completa,) = ler_registro(saida)
    # A retomada completa a mesma entrada, com a data e o commit de quando foi criada.
    assert completa["sha256_metricas"] == sha256((saida / METRICAS).read_bytes()).hexdigest()
    assert completa["metricas_referencia"]
    vazios = {"metricas_referencia": None, "sha256_metricas": None}
    assert completa | vazios == incompleta
    for arquivo in RELATORIOS:
        assert (saida / arquivo).read_bytes() == (avaliado / arquivo).read_bytes()


def test_codigo_alterado_durante_a_avaliacao_impede_publicar(
    saida: Path, copia: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    antes = foto(saida)
    comparar = avaliacao_teste.comparar_modelos

    def alterar(*args: object) -> dict[str, pd.DataFrame]:
        with (copia / "src/projeto_a/avaliacao.py").open("a", encoding="utf-8") as arquivo:
            arquivo.write("\nALTERADO = 1\n")
        return comparar(*args)

    monkeypatch.setattr(avaliacao_teste, "comparar_modelos", alterar)
    assert main(AVALIAR) == 1
    assert "projeto_a treinar" in capsys.readouterr().err
    assert ler_registro(saida)[0]["sha256_metricas"] is None
    assert set(foto(saida)) == {*antes, REGISTRO}


def test_entrada_incompleta_so_aceita_o_mesmo_contexto(
    saida: Path,
    leituras: list[Leitura],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def falhar(*args: object) -> None:
        raise OSError("disco cheio")

    with monkeypatch.context() as falha:
        falha.setattr(avaliacao_teste, "comparar_modelos", falhar)
        assert main(AVALIAR) == 1
    (incompleta,) = ler_registro(saida)
    treinar_com_outra_logistica(monkeypatch)
    arquivos = foto(saida)
    leituras.clear()
    capsys.readouterr()

    assert main(AVALIAR) == 1
    assert "--nova-avaliacao" in capsys.readouterr().err
    assert foto(saida) == arquivos
    assert leituras == []

    # Com a opção, a entrada antiga continua incompleta e a nova é a do outro contexto.
    assert main(NOVA) == 0
    primeira, segunda = ler_registro(saida)
    assert primeira == incompleta
    assert segunda["impressao"] == manifesto(saida)["impressao"] != incompleta["impressao"]
    assert segunda["sha256_metricas"]


def test_modo_adiado_deixa_a_entrada_para_quem_publica(
    engine: Engine, saida: Path, tmp_path: Path
) -> None:
    persistente = tmp_path / "persistente/teste_registro.json"

    def rodar() -> list[Path]:
        with engine.connect() as conn:
            return rodar_avaliacao(
                conn,
                saida / "models",
                saida / "reports",
                registro_path=persistente,
                adiar_conclusao=True,
            )

    assert rodar() == [*(saida / arquivo for arquivo in RELATORIOS), persistente]
    assert not (saida / REGISTRO).exists()
    (incompleta,) = json.loads(persistente.read_text(encoding="utf-8"))
    assert incompleta["sha256_metricas"] is None
    assert len(ler_csv(saida / METRICAS)) == 9
    antes = persistente.read_bytes()

    with pytest.raises(avaliacao_teste.TesteJaAvaliado):
        concluir_registro(persistente, "0" * 64, saida / METRICAS)
    assert persistente.read_bytes() == antes

    concluir_registro(persistente, incompleta["impressao"], saida / METRICAS)
    completo = persistente.read_bytes()
    (entrada,) = json.loads(completo)
    assert entrada["sha256_metricas"] == sha256((saida / METRICAS).read_bytes()).hexdigest()
    rodar()
    concluir_registro(persistente, incompleta["impressao"], saida / METRICAS)
    assert persistente.read_bytes() == completo


# Recusas antes de ler o teste


def _editar_json(caminho: Path, editar: Callable[[dict], None]) -> None:
    conteudo = json.loads(caminho.read_text(encoding="utf-8"))
    editar(conteudo)
    caminho.write_text(json.dumps(conteudo), encoding="utf-8")


def _trocar_impressao_dos_modelos(pasta: Path) -> None:
    caminho = pasta / "models/modelos.joblib"
    joblib.dump(joblib.load(caminho) | {"impressao": "0" * 64}, caminho)


def _trocar_modelo_salvo(pasta: Path) -> None:
    """Outro estimador com a impressão antiga: só refazer o contexto percebe."""
    caminho = pasta / "models/modelos.joblib"
    salvo = joblib.load(caminho)
    salvo["modelos"]["logistica"].named_steps["modelo"].set_params(max_iter=999)
    joblib.dump(salvo, caminho)


def _editar_validacao(pasta: Path, editar: Callable[[pd.DataFrame], pd.DataFrame]) -> None:
    caminho = pasta / "reports/validacao.csv"
    editar(pd.read_csv(caminho, dtype=str, keep_default_na=False)).to_csv(caminho, index=False)


def _mover_impressao(tabela: pd.DataFrame) -> pd.DataFrame:
    return tabela.assign(impressao=np.roll(tabela["impressao"], 1))


ARTEFATOS = ("models/manifest_modelos.json", "models/modelos.joblib", "reports/validacao.csv")
INCOMPATIVEIS: dict[str, Callable[[Path], object]] = {
    **{f"{nome} ausente": lambda p, n=nome: (p / n).unlink() for nome in ARTEFATOS},
    **{f"{nome} ilegível": lambda p, n=nome: (p / n).write_bytes(b"\xff") for nome in ARTEFATOS},
    "manifesto sem contexto": lambda p: (p / ARTEFATOS[0]).write_text("{}", "utf-8"),
    "impressão do manifesto": lambda p: _editar_json(
        p / ARTEFATOS[0], lambda m: m.update(impressao="0" * 64)
    ),
    "escolhido do manifesto": lambda p: _editar_json(
        p / ARTEFATOS[0], lambda m: m["contexto"].update(escolhido="recencia")
    ),
    "impressão dos modelos": _trocar_impressao_dos_modelos,
    "modelo trocado": _trocar_modelo_salvo,
    "impressão da validação": lambda p: _editar_validacao(
        p, lambda t: t.assign(impressao=np.where(t["impressao"] == "", "", "0" * 64))
    ),
    "impressão em outra linha": lambda p: _editar_validacao(p, _mover_impressao),
    "validação sem um modelo": lambda p: _editar_validacao(
        p, lambda t: t[t["modelo"] != "recencia"]
    ),
}


@pytest.mark.parametrize("com_registro", [False, True])
@pytest.mark.parametrize("comando", [AVALIAR, NOVA], ids=["avaliar", "nova"])
@pytest.mark.parametrize("problema", INCOMPATIVEIS)
def test_modelos_incompativeis_pedem_treinar_sem_ler_o_teste(
    avaliado: Path,
    saida: Path,
    leituras: list[Leitura],
    capsys: pytest.CaptureFixture[str],
    problema: str,
    comando: list[str],
    com_registro: bool,
) -> None:
    if com_registro:
        shutil.copy(avaliado / REGISTRO, saida / REGISTRO)
    INCOMPATIVEIS[problema](saida)
    antes = foto(saida)
    assert main(comando) == 1
    assert "python -m projeto_a treinar" in capsys.readouterr().err
    assert foto(saida) == antes
    assert leituras == []


@pytest.mark.parametrize("com_registro", [False, True])
@pytest.mark.parametrize("comando", [AVALIAR, NOVA], ids=["avaliar", "nova"])
@pytest.mark.parametrize(
    ("arquivo", "etapa"),
    [
        ("sql/010_tipar_operacoes.sql", "carregar"),
        ("sql/120_rfv.sql", "variaveis"),
        ("src/projeto_a/modelos.py", "treinar"),
        ("src/projeto_a/avaliacao_teste.py", "treinar"),
        ("uv.lock", "carregar"),
    ],
)
def test_versao_desatualizada_e_recusada_sem_ler_o_teste(
    avaliado: Path,
    saida: Path,
    copia: Path,
    leituras: list[Leitura],
    capsys: pytest.CaptureFixture[str],
    arquivo: str,
    etapa: str,
    comando: list[str],
    com_registro: bool,
) -> None:
    if com_registro:
        shutil.copy(avaliado / REGISTRO, saida / REGISTRO)
    antes = foto(saida)
    with (copia / arquivo).open("a", encoding="utf-8") as alterado:
        alterado.write("\n# alterado\n")
    assert main(comando) == 1
    assert f"python -m projeto_a {etapa}" in capsys.readouterr().err
    assert foto(saida) == antes
    assert leituras == []


@pytest.mark.parametrize("comando", [AVALIAR, NOVA], ids=["avaliar", "nova"])
def test_base_diferente_da_dos_modelos_pede_treinar(
    engine: Engine,
    saida_avaliada: Path,
    metadados: dict[str, dict],
    leituras: list[Leitura],
    capsys: pytest.CaptureFixture[str],
    comando: list[str],
) -> None:
    antes = foto(saida_avaliada)
    _alterar_metadados(engine)
    leituras.clear()
    assert main(comando) == 1
    assert "python -m projeto_a treinar" in capsys.readouterr().err
    assert foto(saida_avaliada) == antes
    assert leituras == []


@pytest.mark.parametrize("comando", [AVALIAR, NOVA], ids=["avaliar", "nova"])
@pytest.mark.parametrize(
    ("arquivo", "etapa", "problema"),
    [
        *((POPULACAO, "variaveis", p) for p in ("ausente", "ilegível", "sem um corte", "repetida")),
        # A estabilidade tem mais de uma linha por corte.
        *((ESTABILIDADE, "treinar", p) for p in ("ausente", "ilegível", "sem um corte")),
    ],
)
def test_relatorio_que_o_teste_completa_e_conferido_antes_do_registro(
    saida: Path,
    leituras: list[Leitura],
    capsys: pytest.CaptureFixture[str],
    arquivo: str,
    etapa: str,
    problema: str,
    comando: list[str],
) -> None:
    caminho = saida / arquivo
    linhas = caminho.read_bytes().splitlines(keepends=True)
    if problema == "ausente":
        caminho.unlink()
    elif problema == "ilegível":
        caminho.write_bytes(b"\xff")
    elif problema == "sem um corte":
        caminho.write_bytes(b"".join([linhas[0], *linhas[2:]]))
    else:
        caminho.write_bytes(b"".join([*linhas, linhas[-1]]))
    antes = foto(saida)
    assert main(comando) == 1
    assert f"python -m projeto_a {etapa}" in capsys.readouterr().err
    assert foto(saida) == antes
    assert leituras == []


@pytest.mark.parametrize("comando", [AVALIAR, NOVA], ids=["avaliar", "nova"])
def test_registro_ilegivel_impede_ate_a_nova_avaliacao(
    saida: Path, leituras: list[Leitura], capsys: pytest.CaptureFixture[str], comando: list[str]
) -> None:
    (saida / REGISTRO).write_bytes(b"[{")
    antes = foto(saida)
    assert main(comando) == 1
    assert "ilegível" in capsys.readouterr().err
    assert foto(saida) == antes
    assert leituras == []


def test_coluna_proibida_para_antes_do_registro(
    saida: Path,
    leituras: list[Leitura],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    antes = foto(saida)
    monkeypatch.setattr(variaveis, "FEATURES", (*FEATURES, "genero"))
    assert main(AVALIAR) == 1
    assert "genero" in capsys.readouterr().err
    assert foto(saida) == antes
    assert leituras == []
