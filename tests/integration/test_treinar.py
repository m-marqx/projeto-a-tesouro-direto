"""`treinar` pela CLI no cenário volumoso (MOD-05, MOD-06, AD-010).

O cenário é carregado uma vez para o módulo: quem altera o banco o devolve como estava.
"""

import csv
import json
import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
import pytest
from sqlalchemy import Engine, text

from projeto_a import config, cortes, treino, variaveis
from projeto_a.__main__ import main
from projeto_a.amostra import na_amostra
from projeto_a.cortes import montar_cortes
from projeto_a.hipoteses import ler_coorte
from projeto_a.modelos import CANDIDATOS, impressao, ranking
from projeto_a.variaveis import FEATURES
from projeto_a.versoes import versao_etapa
from tests.fixtures.sintetico import cenario_volumoso, gravar_lote

pytestmark = pytest.mark.integration

ARQUIVOS = {
    "models/manifest_modelos.json",
    "models/modelos.joblib",
    "reports/estabilidade.csv",
    "reports/validacao.csv",
}


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


@pytest.fixture(scope="module")
def pronto(engine: Engine, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Pasta com o lote bruto e as saídas do primeiro `treinar`, com a base no banco."""
    pasta = tmp_path_factory.mktemp("volumoso")
    gravar_lote(pasta / "raw", *cenario_volumoso())
    with pytest.MonkeyPatch.context() as sessao:
        apontar(sessao, pasta)
        assert main(["carregar"]) == 0
        assert main(["variaveis"]) == 0
        (pasta / "reports/populacao_cortes.csv").unlink()
        (pasta / "reports/qualidade_carga.csv").unlink()
        assert main(["treinar"]) == 0
    return pasta


def apontar(ambiente: pytest.MonkeyPatch, pasta: Path) -> None:
    for nome, sub in (("RAW_DIR", "raw"), ("REPORTS_DIR", "reports"), ("MODELS_DIR", "models")):
        ambiente.setattr(config, nome, pasta / sub)


@pytest.fixture
def saida(pronto: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Cópia das saídas prontas, que o teste pode refazer ou estragar."""
    for sub in ("reports", "models"):
        shutil.copytree(pronto / sub, tmp_path / sub)
    apontar(monkeypatch, tmp_path)
    return tmp_path


@pytest.fixture
def metadados(engine: Engine) -> Iterator[dict[str, dict]]:
    """Metadados do banco, repostos no fim do teste."""
    with engine.connect() as conn:
        originais = dict(conn.execute(text("TABLE metadados_pipeline")).all())
    yield originais
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM metadados_pipeline"))
        conn.execute(
            text("INSERT INTO metadados_pipeline VALUES (:etapa, CAST(:conteudo AS jsonb))"),
            [{"etapa": e, "conteudo": json.dumps(c)} for e, c in originais.items()],
        )


def foto(pasta: Path) -> dict[str, bytes]:
    return {
        arquivo.relative_to(pasta).as_posix(): arquivo.read_bytes()
        for sub in ("models", "reports")
        for arquivo in (pasta / sub).glob("*")
    }


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def manifesto(pasta: Path) -> dict:
    return json.loads((pasta / "models/manifest_modelos.json").read_text(encoding="utf-8"))


@pytest.fixture
def sem_ajuste(monkeypatch: pytest.MonkeyPatch) -> None:
    """Falha o teste se algum modelo chegar a ser ajustado."""

    def ajustar(*args: object) -> None:
        raise AssertionError("o treino não podia começar")

    monkeypatch.setattr(treino, "ajustar", ajustar)


def test_cenario_volumoso_tem_volume_sinal_e_coorte(engine: Engine, pronto: Path) -> None:
    with engine.connect() as conn:
        codigos = conn.scalars(text("SELECT codigo_investidor FROM entidades")).all()
        base = variaveis.ler_base(conn, ["treino", "validacao"])
        coorte = ler_coorte(conn, date(2023, 1, 1))
        no_teste = conn.scalar(text("SELECT count(*) FROM base_modelo WHERE papel = 'teste'"))
    assert len(codigos) == 3000
    assert all(na_amostra(codigo, 10) for codigo in codigos)
    assert (coorte["grupo"].value_counts() >= 100).sum() >= 2
    assert no_teste > 1000
    por_corte = base.groupby("corte")["alvo"]
    assert len(por_corte) == 4
    assert por_corte.size().min() > 500
    assert por_corte.mean().between(0.2, 0.8).all()
    # Quem para de comprar estava parado há mais tempo.
    dias = base.groupby("alvo")["dias_desde_ultima_compra"].mean()
    assert dias[1] > 1.5 * dias[0]


def test_treinar_grava_modelos_manifesto_e_relatorios(engine: Engine, pronto: Path) -> None:
    assert set(foto(pronto)) == ARQUIVOS
    gravado = manifesto(pronto)
    contexto = gravado["contexto"]
    with engine.connect() as conn:
        base = dict(conn.execute(text("TABLE metadados_pipeline")).all())["base"]

    validacao = ler_csv(pronto / "reports/validacao.csv")
    assert list(validacao[0]) == [
        "modelo", "cortes_de_treino", "n", "taxa_base", "pr_auc", "roc_auc", "brier",
        "captura_10", "escolhido", "concorrente", "recalibrado", "impressao",
    ]  # fmt: skip
    assert [linha["modelo"] for linha in validacao] == list(CANDIDATOS)
    escolhida = next(linha for linha in validacao if linha["escolhido"] == "True")
    assert [linha["impressao"] for linha in validacao] == [
        gravado["impressao"] if linha is escolhida else "" for linha in validacao
    ]
    assert gravado["impressao"] == impressao(contexto)
    assert all(len(linha["pr_auc"].partition(".")[2]) == 6 for linha in validacao)

    assert contexto["escolhido"] == escolhida["modelo"]
    assert [contexto["concorrente"]] == [
        linha["modelo"] for linha in validacao if linha["concorrente"] == "True"
    ]
    boosting = [nome for nome in contexto["modelos"] if nome.startswith("hgb_")]
    assert set(contexto["modelos"]) == {"recencia", "logistica", *boosting}
    assert len(boosting) == 1
    for nome, modelo in contexto["modelos"].items():
        recalibrado = nome == escolhida["modelo"] and escolhida["recalibrado"] == "True"
        assert (modelo["calibrador"] is not None) == recalibrado
    assert contexto["dados"] == sorted(
        [item["dataset"], item["id"], item["sha256"]] for item in base["carga"]["manifesto"]
    )
    assert len(contexto["dados"]) == 14
    assert contexto["amostra"] == {"pct": 10, "sal": "projeto-a"}
    assert (contexto["inicio_cobertura"], contexto["fim_cobertura"]) == ("2023-01-01", "2026-11-30")
    assert [c["data"] for c in contexto["cortes"]] == [str(c.data) for c in cortes.CORTES]
    assert contexto["cortes"][-1]["fim_alvo"] == "2026-11-30"
    assert contexto["meses_historico_vencimentos"] == 17
    assert contexto["codigo_compra"] == "C"
    assert contexto["features"] == list(FEATURES)
    assert contexto["pipeline"] == {
        "versao_carga": versao_etapa("carga"),
        "versao_base": versao_etapa("base"),
        "versao_modelagem": versao_etapa("modelagem"),
    }
    assert contexto["avaliacao"]["paired_bootstrap"] == {"n_boot": 1000, "seed": 42}
    assert contexto["avaliacao"]["capture_at_k"] == {"ks": [0.05, 0.1, 0.2, 0.3]}

    estabilidade = ler_csv(pronto / "reports/estabilidade.csv")
    assert list(estabilidade[0]) == [
        "corte", "papel", "modelo", "cortes_de_treino", "n", "taxa_base", "pr_auc", "roc_auc",
        "brier", "captura_10", "calibrado",
    ]  # fmt: skip
    chaves = [(linha["corte"], linha["modelo"]) for linha in estabilidade]
    assert len(chaves) == len(set(chaves))
    assert {corte for corte, _ in chaves} == {str(c.data) for c in cortes.CORTES[:-1]}


def test_modelos_salvos_reproduzem_a_validacao(engine: Engine, pronto: Path) -> None:
    salvo = joblib.load(pronto / "models/modelos.joblib")
    contexto = manifesto(pronto)["contexto"]
    assert salvo["impressao"] == manifesto(pronto)["impressao"]
    assert set(salvo["modelos"]) == set(contexto["modelos"])
    calibradores = [m["calibrador"] for m in contexto["modelos"].values()]
    assert (salvo["calibrado"] is None) == (calibradores == [None] * 3)
    with engine.connect() as conn:
        validacao = variaveis.ler_base(conn, ["validacao"])
    linhas = {linha["modelo"]: linha for linha in ler_csv(pronto / "reports/validacao.csv")}
    for nome, modelo in salvo["modelos"].items():
        X = validacao[list(FEATURES)]
        medidas = treino._medir(
            validacao["alvo"].to_numpy(),
            ranking(modelo, X),
            modelo.predict_proba(X)[:, 1],
            validacao["codigo_investidor"],
        )
        for metrica, valor in medidas.items():
            assert linhas[nome][metrica] == f"{valor:.6f}"


def test_repeticao_e_manifesto_bruto_alterado_dao_o_mesmo_resultado(
    pronto: Path, saida: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # O manifesto bruto já é de outro lote, ainda não carregado: vale a proveniência do banco.
    (saida / "raw").mkdir()
    itens = json.loads((pronto / "raw/manifest.json").read_text(encoding="utf-8"))
    novos = [item | {"sha256": "0" * 64} for item in itens]
    (saida / "raw/manifest.json").write_text(json.dumps(novos), encoding="utf-8")
    shutil.rmtree(saida / "models")
    shutil.rmtree(saida / "reports")

    assert main(["treinar"]) == 0

    assert [Path(linha) for linha in capsys.readouterr().out.splitlines()] == [
        saida / "models/modelos.joblib",
        saida / "models/manifest_modelos.json",
        saida / "reports/validacao.csv",
        saida / "reports/estabilidade.csv",
    ]
    antes, depois = foto(pronto), foto(saida)
    assert set(depois) == ARQUIVOS
    for nome in ARQUIVOS - {"models/modelos.joblib"}:
        assert depois[nome] == antes[nome], nome


@pytest.mark.parametrize(("etapa", "comando"), [("base", "variaveis"), ("carga", "carregar")])
def test_sem_metadados_pede_a_etapa_que_falta(
    engine: Engine,
    saida: Path,
    metadados: dict[str, dict],
    sem_ajuste: None,
    capsys: pytest.CaptureFixture[str],
    etapa: str,
    comando: str,
) -> None:
    antes = foto(saida)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM metadados_pipeline WHERE etapa = :e"), {"e": etapa})
    assert main(["treinar"]) == 1
    assert f"python -m projeto_a {comando}" in capsys.readouterr().err
    assert foto(saida) == antes


def test_calendario_incompativel_impede_o_treino(
    saida: Path,
    sem_ajuste: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    antes = foto(saida)
    monkeypatch.setattr(cortes, "CORTES", montar_cortes(date(2026, 4, 30)))
    assert main(["treinar"]) == 1
    assert "python -m projeto_a variaveis" in capsys.readouterr().err
    assert foto(saida) == antes


def test_base_sem_um_corte_impede_o_treino(
    saida: Path,
    sem_ajuste: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ler = variaveis.ler_base
    monkeypatch.setattr(variaveis, "ler_base", lambda conn, papeis: ler(conn, ["treino"]))
    assert main(["treinar"]) == 1
    assert "projeto_a variaveis" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("arquivo", "comando"),
    [("sql/010_tipar_operacoes.sql", "carregar"), ("sql/120_rfv.sql", "variaveis")],
)
def test_sql_alterado_exige_refazer_a_primeira_etapa_afetada(
    saida: Path,
    copia: Path,
    sem_ajuste: None,
    capsys: pytest.CaptureFixture[str],
    arquivo: str,
    comando: str,
) -> None:
    antes = foto(saida)
    with (copia / arquivo).open("a", encoding="utf-8") as saida_sql:
        saida_sql.write("\n-- alterado\n")
    assert main(["treinar"]) == 1
    assert f"python -m projeto_a {comando}" in capsys.readouterr().err
    assert foto(saida) == antes


def test_base_reconstruida_muda_a_identidade_e_documentacao_nao(
    pronto: Path, saida: Path, copia: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    antes = manifesto(pronto)
    (copia / "README.md").write_text("outro", encoding="utf-8")
    assert main(["treinar"]) == 0
    assert manifesto(saida) == antes

    with (copia / "sql/120_rfv.sql").open("a", encoding="utf-8") as arquivo:
        arquivo.write("\n-- alterado\n")
    try:
        assert main(["variaveis"]) == 0
        assert main(["treinar"]) == 0
        depois = manifesto(saida)
    finally:
        monkeypatch.setattr("projeto_a.versoes.RAIZ", config.RAIZ)
        assert main(["variaveis"]) == 0  # devolve a base da versão original aos outros testes

    versoes_antes, versoes_depois = (m["contexto"]["pipeline"] for m in (antes, depois))
    assert versoes_depois["versao_base"] != versoes_antes["versao_base"]
    assert versoes_depois["versao_carga"] == versoes_antes["versao_carga"]
    assert depois["impressao"] != antes["impressao"]
    linhas = [ler_csv(p / "reports/validacao.csv") for p in (pronto, saida)]
    assert [linha["pr_auc"] for linha in linhas[0]] == [linha["pr_auc"] for linha in linhas[1]]


@pytest.mark.parametrize("alvo", ["src/projeto_a/modelos.py", "metadados"])
def test_mudanca_durante_o_treino_impede_publicar(
    engine: Engine,
    saida: Path,
    copia: Path,
    metadados: dict[str, dict],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    alvo: str,
) -> None:
    antes = foto(saida)
    original = treino.estabilidade

    def alterar(base: pd.DataFrame, escolhido: str) -> pd.DataFrame:
        if alvo == "metadados":
            with engine.begin() as conn:
                # Carga e base refeitas juntas, com outro lote: cada uma é válida, mas é outra.
                conn.execute(
                    text(
                        "UPDATE metadados_pipeline SET conteudo = CASE etapa"
                        " WHEN 'carga' THEN jsonb_set(conteudo, '{pct}', '20')"
                        " ELSE jsonb_set(conteudo, '{carga,pct}', '20') END"
                    )
                )
        else:
            with (copia / alvo).open("a", encoding="utf-8") as arquivo:
                arquivo.write("\nALTERADO = 1\n")
        return original(base, escolhido)

    monkeypatch.setattr(treino, "estabilidade", alterar)
    assert main(["treinar"]) == 1
    erro = capsys.readouterr().err
    assert ("A base mudou durante o treino" if alvo == "metadados" else "projeto_a treinar") in erro
    assert foto(saida) == antes


def test_falha_ao_publicar_preserva_os_modelos_anteriores(
    saida: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for arquivo in (saida / "models").glob("*"):
        arquivo.write_bytes(b"anterior")
    antes = foto(saida)

    def falhar(*args: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr(treino, "gravar_tabela", falhar)
    assert main(["treinar"]) == 1
    assert "disco cheio" in capsys.readouterr().err
    assert foto(saida) == antes
