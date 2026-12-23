"""`treinar` numa base sintética em que o alvo depende da recência e de um valor."""

from collections.abc import Iterator
from datetime import date

import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.preprocessing import OneHotEncoder, StandardScaler, TargetEncoder

from projeto_a import cortes, treino, variaveis
from projeto_a.amostra import bucket
from projeto_a.avaliacao import calibration_table, capture_at_k
from projeto_a.cortes import CORTES, montar_cortes
from projeto_a.modelos import CANDIDATOS, RareGrouper, Recencia
from projeto_a.treino import ResultadoTreino, estabilidade, treinar
from projeto_a.variaveis import CATEGORICAS, FEATURES, LeakageError

N = 1500  # linhas por corte
METRICAS = ["pr_auc", "roc_auc", "brier", "captura_10"]


def criar_base(cortes: tuple = CORTES, invertido: date | None = None) -> pd.DataFrame:
    """Cortes de treino e validação com códigos diferentes em cada um."""
    rng = np.random.default_rng(0)
    partes = []
    for i, corte in enumerate(c for c in cortes if c.papel != "teste"):
        X = pd.DataFrame({c: rng.integers(0, 10, N).astype(float) for c in FEATURES})
        X["dias_desde_ultima_compra"] = rng.integers(0, 366, N).astype(float)
        X["valor_compras_12m"] = rng.normal(0, 1000, N).round(2)
        X["uf"] = rng.choice(["SP", "RJ", "MG"], N).astype(object)
        X["profissao"] = rng.choice(["Médico", "Ator"], N).astype(object)
        logito = (X["dias_desde_ultima_compra"] - 183) / 90 - X["valor_compras_12m"] / 500
        if corte.data == invertido:
            logito = -logito
        partes.append(
            X.assign(
                corte=corte.data,
                papel=corte.papel,
                codigo_investidor=[f"c{i}-{j}" for j in range(N)],
                alvo=(rng.random(N) < 1 / (1 + np.exp(-logito))).astype(int),
            )
        )
    return pd.concat(partes, ignore_index=True)


@pytest.fixture(scope="module")
def base() -> pd.DataFrame:
    return criar_base()


@pytest.fixture(scope="module")
def resultado(base: pd.DataFrame) -> ResultadoTreino:
    return treinar(base)


def test_validacao_tem_seis_linhas_e_um_escolhido(resultado: ResultadoTreino) -> None:
    tabela = resultado.validacao
    assert tabela["modelo"].tolist() == list(CANDIDATOS)
    assert set(tabela["cortes_de_treino"]) == {"2024-05-31;2024-11-30;2025-05-31"}
    assert set(tabela["n"]) == {N}
    assert tabela.loc[tabela["escolhido"], "modelo"].tolist() == [resultado.escolhido]
    assert tabela.loc[tabela["concorrente"], "modelo"].tolist() == [resultado.concorrente]
    assert resultado.concorrente != "recencia"
    assert resultado.escolhido == resultado.concorrente
    pr_auc = tabela.set_index("modelo")["pr_auc"]
    assert pr_auc[resultado.escolhido] > pr_auc["recencia"] + 0.05


def test_metricas_da_validacao_sao_as_dos_modelos_antes_da_recalibracao(
    base: pd.DataFrame, resultado: ResultadoTreino
) -> None:
    validacao = base[base["papel"] == "validacao"]
    X, y = validacao[list(FEATURES)], validacao["alvo"]
    desempate = validacao["codigo_investidor"].map(bucket).to_numpy()
    tabela = resultado.validacao.set_index("modelo")
    assert set(tabela["taxa_base"]) == {y.mean()}
    for nome, modelo in resultado.modelos.items():
        prob = modelo.predict_proba(X)[:, 1]
        # A recência ordena pelos dias brutos, sem os empates da isotônica.
        escore = X["dias_desde_ultima_compra"] if nome == "recencia" else prob
        esperado = [
            average_precision_score(y, escore),
            roc_auc_score(y, escore),
            brier_score_loss(y, prob),
            capture_at_k(y, escore, desempate, ks=(0.1,)).loc[0, "captura"],
        ]
        assert tabela.loc[nome, METRICAS].tolist() == pytest.approx(esperado), nome


@pytest.fixture
def ajustes(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[tuple[str, dict, object]]]:
    """Registra (classe, argumentos, retorno) de cada `fit` e `fit_transform` do scikit-learn."""
    chamadas: list[tuple[str, dict, object]] = []

    def espionar(classe: type, metodo: str) -> None:
        original = getattr(classe, metodo)

        def espiao(self: object, X: object, y: object = None, **outros: object) -> object:
            chamadas.append((classe.__name__, {"self": self, "X": X, "y": y, **outros}, metodo))
            return original(self, X, y, **outros)

        monkeypatch.setattr(classe, metodo, espiao)

    for classe in (
        RareGrouper,
        Recencia,
        SimpleImputer,
        StandardScaler,
        OneHotEncoder,
        LogisticRegression,
        HistGradientBoostingClassifier,
        CalibratedClassifierCV,
    ):
        espionar(classe, "fit")
    espionar(TargetEncoder, "fit_transform")
    yield chamadas


def test_so_linhas_de_treino_chegam_aos_ajustes(
    base: pd.DataFrame, ajustes: list[tuple[str, dict, object]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(treino, "needs_recalibration", lambda tabela: False)
    so_treino = base[base["papel"] == "treino"]

    treinar(base)

    nomes = [nome for nome, _, _ in ajustes]
    contagem = {nome: nomes.count(nome) for nome in set(nomes)}
    # Um RareGrouper por pipeline; a logística tem dois ramos com imputação e três com escala.
    assert contagem == {
        "RareGrouper": 5,
        "Recencia": 1,
        "SimpleImputer": 2,
        "StandardScaler": 3,
        "OneHotEncoder": 1,
        "TargetEncoder": 1,
        "LogisticRegression": 1,
        "HistGradientBoostingClassifier": 4,
    }
    for nome, argumentos, _ in ajustes:
        assert len(argumentos["X"]) == len(so_treino), nome
        if argumentos["y"] is not None:
            assert np.asarray(argumentos["y"]).tolist() == so_treino["alvo"].tolist(), nome
        if hasattr(argumentos["X"], "index"):
            assert argumentos["X"].index.equals(so_treino.index), nome
        if nome in ("RareGrouper", "Recencia"):
            assert list(argumentos["X"].columns) == list(FEATURES)
        # Só o RareGrouper recebe os códigos, e fora de X.
        if nome == "RareGrouper":
            assert list(argumentos["codigos"]) == so_treino["codigo_investidor"].tolist()
        else:
            assert "codigos" not in argumentos


def test_dobras_do_target_encoder_saem_so_do_treino(
    base: pd.DataFrame, ajustes: list[tuple[str, dict, object]]
) -> None:
    treinar(base)
    codificador, X, y = next(
        (args["self"], args["X"], args["y"]) for nome, args, _ in ajustes if nome == "TargetEncoder"
    )
    dobras = list(codificador.cv.split(X, y))
    assert len(dobras) == 5
    assert sorted(np.concatenate([teste for _, teste in dobras])) == list(range(3 * N))
    so_treino = base[base["papel"] == "treino"]
    assert X["profissao"].astype(object).tolist() == so_treino["profissao"].tolist()


def test_categoria_que_so_a_validacao_tem_nao_e_aprendida(base: pd.DataFrame) -> None:
    alterada = base.copy()
    validacao = alterada["papel"] == "validacao"
    # Com 90 códigos no treino, "Raro" só chegaria a 100 contando os da validação.
    alterada.loc[alterada.index[:90], "profissao"] = "Raro"
    alterada.loc[alterada.index[validacao][:500], "profissao"] = "Raro"
    alterada.loc[alterada.index[validacao][500:900], "uf"] = "AC"
    for nome, modelo in treinar(alterada).modelos.items():
        if nome != "recencia":
            categorias = modelo.named_steps["raras"].categorias_
            assert set(categorias["profissao"]) == {"Médico", "Ator", "ignorada", "outras"}
            assert set(categorias["uf"]) == {"SP", "RJ", "MG", "ignorada", "outras"}
            assert set(categorias) == set(CATEGORICAS)


def test_trocar_os_alvos_da_validacao_preserva_os_modelos_base(
    base: pd.DataFrame, resultado: ResultadoTreino
) -> None:
    alterada = base.copy()
    validacao = alterada["papel"] == "validacao"
    alterada.loc[validacao, "alvo"] = 1 - alterada.loc[validacao, "alvo"]

    outro = treinar(alterada)

    X = base.loc[validacao, list(FEATURES)]
    for nome in CANDIDATOS:
        previsto = outro.modelos[nome].predict_proba(X)
        assert previsto.tolist() == resultado.modelos[nome].predict_proba(X).tolist(), nome
    assert outro.validacao["pr_auc"].tolist() != resultado.validacao["pr_auc"].tolist()


@pytest.mark.parametrize("recalibrar", [True, False])
def test_calibrador_sigmoide_usa_so_a_validacao(
    base: pd.DataFrame,
    ajustes: list[tuple[str, dict, object]],
    monkeypatch: pytest.MonkeyPatch,
    recalibrar: bool,
) -> None:
    recebidas = []

    def decidir(tabela: pd.DataFrame) -> bool:
        recebidas.append(tabela)
        return recalibrar

    monkeypatch.setattr(treino, "needs_recalibration", decidir)
    resultado = treinar(base)
    validacao = base[base["papel"] == "validacao"]
    X = validacao[list(FEATURES)]

    # A decisão olha os decis do escolhido na validação, antes do calibrador.
    prob = resultado.modelos[resultado.escolhido].predict_proba(X)[:, 1]
    assert len(recebidas) == 1
    pd.testing.assert_frame_equal(recebidas[0], calibration_table(validacao["alvo"], prob))

    marcados = resultado.validacao.set_index("modelo")["recalibrado"]
    assert marcados[resultado.escolhido] == recalibrar
    assert marcados.sum() == int(recalibrar)
    chamadas = [args for nome, args, _ in ajustes if nome == "CalibratedClassifierCV"]
    if not recalibrar:
        assert resultado.calibrado is None
        assert chamadas == []
        return
    assert len(chamadas) == 1
    assert chamadas[0]["X"].index.equals(validacao.index)
    assert chamadas[0]["y"].tolist() == validacao["alvo"].tolist()
    assert resultado.calibrado.method == "sigmoid"
    assert resultado.calibrado.estimator.estimator is resultado.modelos[resultado.escolhido]
    # A sigmoide muda a probabilidade e preserva a ordem.
    calibrada = resultado.calibrado.predict_proba(X)[:, 1]
    assert calibrada.tolist() != prob.tolist()
    assert (np.diff(calibrada[np.argsort(prob, kind="stable")]) >= 0).all()


def test_coluna_proibida_para_antes_de_qualquer_ajuste(
    base: pd.DataFrame, ajustes: list[tuple[str, dict, object]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(variaveis, "FEATURES", (*FEATURES, "genero"))
    with pytest.raises(LeakageError, match="genero"):
        treinar(base.assign(genero="F"))
    assert ajustes == []


def test_duas_execucoes_dao_o_mesmo_resultado(
    base: pd.DataFrame, resultado: ResultadoTreino
) -> None:
    outro = treinar(base)
    pd.testing.assert_frame_equal(outro.validacao, resultado.validacao, check_exact=True)
    X = base[list(FEATURES)]
    for nome in CANDIDATOS:
        assert (
            outro.modelos[nome].predict_proba(X).tolist()
            == resultado.modelos[nome].predict_proba(X).tolist()
        ), nome


@pytest.mark.parametrize(
    ("pr_auc", "concorrente", "hgb_ref"),
    [
        ((0.70, 0.60, 0.61, 0.62, 0.55, 0.50), "hgb_15_0.1", "hgb_15_0.1"),
        # Cada escolha tem um candidato melhor por menos de 0,005: fica o mais simples.
        ((0.398, 0.400, 0.3995, 0.402, 0.4021, 0.401), "logistica", "hgb_15_0.05"),
    ],
)
def test_recencia_escolhida_tem_concorrente_diferente(
    base: pd.DataFrame,
    monkeypatch: pytest.MonkeyPatch,
    pr_auc: tuple[float, ...],
    concorrente: str,
    hgb_ref: str,
) -> None:
    valores = dict(zip(CANDIDATOS, pr_auc, strict=True))
    medir = treino._medir
    nomes = iter(CANDIDATOS)
    monkeypatch.setattr(
        treino, "_medir", lambda *args: medir(*args) | {"pr_auc": valores[next(nomes)]}
    )
    monkeypatch.setattr(treino, "needs_recalibration", lambda tabela: True)
    resultado = treinar(base)
    assert (resultado.escolhido, resultado.concorrente) == ("recencia", concorrente)
    assert resultado.hgb_ref == hgb_ref
    assert isinstance(resultado.calibrado.estimator.estimator, Recencia)


CALENDARIOS = {
    date(2026, 5, 31): ["2024-05-31", "2024-11-30", "2025-05-31", "2025-11-30"],
    date(2026, 4, 30): ["2024-04-30", "2024-10-31", "2025-04-30", "2025-10-31"],
}


@pytest.mark.parametrize("corte_teste", CALENDARIOS)
@pytest.mark.parametrize("escolhido", ["recencia", "logistica"])
def test_estabilidade_usa_so_os_treinos_anteriores(
    monkeypatch: pytest.MonkeyPatch,
    ajustes: list[tuple[str, dict, object]],
    corte_teste: date,
    escolhido: str,
) -> None:
    calendario = montar_cortes(corte_teste)
    monkeypatch.setattr(cortes, "CORTES", calendario)
    base = criar_base(calendario)
    datas = CALENDARIOS[corte_teste]

    tabela = estabilidade(base, escolhido)

    modelos = ["recencia"] if escolhido == "recencia" else ["recencia", escolhido]
    esperado = [(datas[0], "treino", "recencia", "")] + [
        (data, "validacao" if i == 3 else "treino", modelo, ";".join(datas[:i]))
        for i, data in enumerate(datas)
        if i
        for modelo in modelos
    ]
    chaves = tabela.assign(corte=tabela["corte"].astype(str))
    assert (
        list(
            chaves[["corte", "papel", "modelo", "cortes_de_treino"]].itertuples(
                index=False, name=None
            )
        )
        == esperado
    )
    assert tabela["brier"].isna().tolist() == [True] + [False] * (len(esperado) - 1)
    assert tabela[["pr_auc", "roc_auc", "captura_10"]].notna().all(axis=None)
    assert set(tabela["n"]) == {N}
    assert not tabela["calibrado"].any()

    # Cada ajuste, inclusive o das categorias raras, viu só os cortes anteriores.
    finais = "RareGrouper" if escolhido == "logistica" else "Recencia"
    vistos = [args for nome, args, _ in ajustes if nome == finais]
    assert [len(args["X"]) for args in vistos] == [N, 2 * N, 3 * N]
    for i, args in enumerate(vistos, 1):
        anteriores = base[base["corte"].astype(str).isin(datas[:i])]
        assert args["X"].index.equals(anteriores.index)
        if escolhido == "logistica":
            assert list(args["codigos"]) == anteriores["codigo_investidor"].tolist()


def test_ultima_janela_da_estabilidade_repete_a_validacao(
    base: pd.DataFrame, resultado: ResultadoTreino
) -> None:
    ultima = estabilidade(base, "logistica").query("papel == 'validacao'").set_index("modelo")
    validacao = resultado.validacao.set_index("modelo").loc[ultima.index]
    for coluna in ("cortes_de_treino", "n", "taxa_base", *METRICAS):
        assert ultima[coluna].tolist() == validacao[coluna].tolist(), coluna


def test_primeiro_corte_ordena_pelos_dias(base: pd.DataFrame) -> None:
    primeiro = base[base["corte"] == CORTES[0].data]
    linha = estabilidade(base, "recencia").iloc[0]
    dias, y = primeiro["dias_desde_ultima_compra"], primeiro["alvo"]
    assert linha["taxa_base"] == y.mean()
    assert linha["pr_auc"] == average_precision_score(y, dias)
    assert linha["roc_auc"] == roc_auc_score(y, dias)


def test_sinal_invertido_num_corte_derruba_so_aquele_corte() -> None:
    corte = CORTES[2].data
    tabela = estabilidade(criar_base(invertido=corte), "logistica")
    for modelo in ("recencia", "logistica"):
        do_modelo = tabela[tabela["modelo"] == modelo].set_index("corte")
        queda = do_modelo["roc_auc"] < 0.5
        assert queda[queda].index.tolist() == [corte]
        assert do_modelo["pr_auc"].idxmin() == corte
        # O PR-AUC cai para menos que a taxa base, o de uma ordenação ao acaso.
        assert do_modelo.loc[corte, "pr_auc"] < do_modelo.loc[corte, "taxa_base"]
