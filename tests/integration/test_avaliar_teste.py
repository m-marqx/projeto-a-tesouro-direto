"""`avaliar-teste` pela CLI no cenário volumoso (AVA-01 a AVA-04, AD-010).

Cada comando SQL é anotado com o registro que havia em disco naquele momento. Assim os testes
provam que a entrada existe antes da primeira leitura do teste e que as recusas não leem nada.
"""

import json
import re
import shutil
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial, wraps
from hashlib import sha256
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sqlalchemy import Engine, event, text

from projeto_a import avaliacao_teste, config, modelos, treino, variaveis
from projeto_a.__main__ import main
from projeto_a.avaliacao import paired_bootstrap
from projeto_a.avaliacao_teste import concluir_registro, rodar_avaliacao
from projeto_a.config import RAIZ
from projeto_a.modelos import CANDIDATOS
from projeto_a.variaveis import FEATURES
from tests.fixtures.sintetico import cenario_volumoso, codigos_na_amostra, gravar_lote, operacao
from tests.integration.conftest import apontar, foto, ler_csv, manifesto

pytestmark = pytest.mark.integration

REGISTRO = "reports/teste_registro.json"
METRICAS = "reports/metricas_teste.csv"
DIFERENCAS = "reports/diferencas_teste.csv"
AVALIAR, NOVA = ["avaliar-teste"], ["avaliar-teste", "--nova-avaliacao"]


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


def encurtar(ambiente: pytest.MonkeyPatch) -> None:
    """20 reamostragens em vez de 1.000; o padrão entra no contexto e não muda."""
    ambiente.setattr(avaliacao_teste, "paired_bootstrap", partial(paired_bootstrap, n_boot=20))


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
    return {
        linha[coluna].rstrip("0")
        for arquivo in (METRICAS, DIFERENCAS)
        for linha in ler_csv(avaliado / arquivo)
        for coluna in ("valor", "diferenca", "ic_inf", "ic_sup")
        if coluna in linha
    }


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


# Primeira avaliação


def test_primeira_avaliacao_registra_antes_de_ler_o_teste(
    saida: Path, leituras: list[Leitura], capsys: pytest.CaptureFixture[str]
) -> None:
    antes = datetime.now(UTC) - timedelta(seconds=1)
    assert main(AVALIAR) == 0

    # Uma só leitura, do papel `teste`, com a entrada incompleta já em disco.
    assert len(leituras) == 1
    assert "base_modelo" in leituras[0].comando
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
            "cortes_de_treino": "2024-05-31;2024-11-30;2025-05-31",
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
        str(saida / arquivo) for arquivo in (METRICAS, DIFERENCAS, REGISTRO)
    ]


@pytest.mark.parametrize("vencedor", ["recencia", "logistica", "hgb_31_0.05"])
def test_metricas_e_diferencas_nas_tres_vitorias(
    engine: Engine, saida: Path, monkeypatch: pytest.MonkeyPatch, vencedor: str
) -> None:
    medir, nomes = treino._medir, iter(CANDIDATOS)
    segundo = "hgb_31_0.05" if vencedor == "recencia" else vencedor

    def forcar(*args: object) -> dict[str, float]:
        nome = next(nomes)
        return medir(*args) | {
            "pr_auc": {vencedor: 0.9, segundo: 0.9 - (vencedor != segundo) / 10}.get(nome, 0.5)
        }

    with monkeypatch.context() as forcado:
        forcado.setattr(treino, "_medir", forcar)
        # Com `wraps`, o nome e os padrões da função, que entram no contexto, continuam os mesmos.
        sempre = wraps(treino.needs_recalibration)(lambda tabela: True)
        forcado.setattr(treino, "needs_recalibration", sempre)
        forcado.setattr(treino, "estabilidade", lambda base, escolhido: pd.DataFrame({"corte": []}))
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


# Repetição e nova avaliação


def test_repetir_da_os_mesmos_arquivos_e_nao_toca_o_registro(
    saida_avaliada: Path, leituras: list[Leitura]
) -> None:
    antes, gravado_em = foto(saida_avaliada), (saida_avaliada / REGISTRO).stat().st_mtime_ns
    for arquivo in (METRICAS, DIFERENCAS):
        (saida_avaliada / arquivo).unlink()
    assert main(AVALIAR) == 0
    assert foto(saida_avaliada) == antes
    assert (saida_avaliada / REGISTRO).stat().st_mtime_ns == gravado_em
    assert len(leituras) == 1


@pytest.mark.parametrize("conjunto", ["validacao_referencia", "metricas_referencia"])
@pytest.mark.parametrize("desvio", [0.0001, -0.0001, 0.0002, -0.0002])
def test_variacao_numerica_so_diverge_acima_da_tolerancia(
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
    for arquivo in (METRICAS, DIFERENCAS):
        (saida_avaliada / arquivo).write_bytes(b"anterior")
    anteriores = foto(saida_avaliada)

    dentro = abs(desvio) <= 0.0001
    assert main(AVALIAR) == (0 if dentro else 1)

    assert (saida_avaliada / REGISTRO).read_bytes() == registro
    assert foto(saida_avaliada) == (originais if dentro else anteriores)
    if not dentro:
        erro = capsys.readouterr().err
        assert f"{coluna} de " in erro
        # Divergência na validação é percebida antes de ler o teste.
        assert len(leituras) == (0 if conjunto == "validacao_referencia" else 1)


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
    # Depois do corte de 2026-05-31: só o alvo do teste enxerga estas compras.
    operacoes["2026"] += [operacao(c, "15/08/2026") for c in codigos_na_amostra(300)]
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
        else:
            falha.setattr(avaliacao_teste, etapa, falhar)
        assert main(AVALIAR) == 1

    # A entrada existe, incompleta, e nenhum número do teste escapou.
    (incompleta,) = ler_registro(saida)
    assert (incompleta["metricas_referencia"], incompleta["sha256_metricas"]) == (None, None)
    escrito = capsys.readouterr()
    visivel = escrito.out + escrito.err + caplog.text + (saida / REGISTRO).read_text("utf-8")
    assert [numero for numero in numeros_do_teste(avaliado) if numero in visivel] == []
    publicados = {METRICAS, DIFERENCAS} if publicou else set()
    assert set(foto(saida)) == {*antes, REGISTRO, *publicados}
    assert {nome: foto(saida)[nome] for nome in antes} == antes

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
    assert (saida / METRICAS).read_bytes() == (avaliado / METRICAS).read_bytes()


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

    assert rodar() == [saida / METRICAS, saida / DIFERENCAS, persistente]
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
