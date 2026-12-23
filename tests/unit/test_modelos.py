import json
import math
import pickle
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.isotonic import IsotonicRegression
from sklearn.pipeline import make_pipeline

from projeto_a.modelos import (
    CANDIDATOS,
    CONTAGENS,
    FRACOES,
    MONETARIAS,
    RareGrouper,
    Recencia,
    build_hgb,
    build_logreg,
    configuracao,
    construir_modelo,
    impressao,
    ranking,
    selecionar,
    signed_log1p,
)
from projeto_a.variaveis import CATEGORICAS, FEATURES
from projeto_a.versoes import versao_etapa


def linhas(coluna: str, contagens: dict[str | None, int]) -> tuple[pd.DataFrame, list[str]]:
    """Uma linha por investidor de cada categoria, com códigos distintos entre todas elas."""
    X = pd.DataFrame({coluna: [c for c, n in contagens.items() for _ in range(n)]}, dtype=object)
    return X, [f"investidor-{i}" for i in range(len(X))]


def test_raras_retem_250_por_frequencia_e_nome() -> None:
    # p000 a p199 têm 101 investidores. As outras 100 empatam em 100 e entram por nome.
    contagens = {f"p{i:03d}": 101 if i < 200 else 100 for i in reversed(range(300))}
    X, codigos = linhas("profissao", contagens)

    transformado = RareGrouper(["profissao"]).fit_transform(X, codigos=codigos)["profissao"]

    retidas = [f"p{i:03d}" for i in range(250)]
    assert transformado.cat.categories.tolist() == [*retidas, "ignorada", "outras"]
    assert set(transformado[X["profissao"] == "p249"]) == {"p249"}
    assert set(transformado[X["profissao"] == "p250"]) == {"outras"}


def test_raras_mantem_o_tipo_com_vazio_e_categoria_inedita() -> None:
    X, codigos = linhas("uf", {"SP": 120, None: 150, "AC": 5})
    agrupador = RareGrouper(["uf"]).fit(X, codigos=codigos)
    novo = pd.DataFrame({"uf": [None, "ZZ", "SP", np.nan, "AC"], "valor": range(5)})

    previsto = agrupador.transform(novo)

    assert previsto["uf"].tolist() == ["ignorada", "outras", "SP", "ignorada", "outras"]
    assert previsto["uf"].dtype == agrupador.transform(X)["uf"].dtype
    assert previsto["uf"].cat.categories.tolist() == ["SP", "ignorada", "outras"]
    assert previsto["valor"].tolist() == list(range(5))
    assert novo["uf"].tolist()[1] == "ZZ"


def test_categoria_com_nome_reservado_nao_duplica_o_nivel() -> None:
    X, codigos = linhas("profissao", {"outras": 150, "ignorada": 150, "Médico": 100})
    transformado = RareGrouper(["profissao"]).fit_transform(X, codigos=codigos)["profissao"]
    assert transformado.cat.categories.tolist() == ["Médico", "ignorada", "outras"]
    assert transformado.astype(object).tolist() == X["profissao"].tolist()


@pytest.mark.parametrize("coluna", ["uf", "profissao"])
def test_raras_contam_codigos_distintos_e_nao_linhas(coluna: str) -> None:
    X, codigos = linhas(coluna, {"com_34": 34, "com_99": 99, "com_100": 100})
    # Os mesmos investidores nos três cortes, com o índice repetido: com_34 tem 102 linhas.
    X, codigos = pd.concat([X] * 3), codigos * 3
    assert (X[coluna] == "com_34").sum() == 102

    agrupador = RareGrouper([coluna]).fit(X, codigos=codigos)

    assert agrupador.categorias_ == {coluna: ["com_100", "ignorada", "outras"]}
    assert set(agrupador.transform(X)[coluna]) == {"com_100", "outras"}
    assert b"investidor-" not in pickle.dumps(agrupador)


def test_raras_exigem_codigos_alinhados() -> None:
    X, codigos = linhas("uf", {"SP": 100})
    with pytest.raises(TypeError, match="codigos"):
        RareGrouper(["uf"]).fit(X)
    with pytest.raises(ValueError):
        RareGrouper(["uf"]).fit(X, codigos=codigos[:-1])


def test_raras_recebem_codigos_pelo_pipeline() -> None:
    X, codigos = linhas("uf", {"SP": 100, "AC": 99})
    pipeline = clone(make_pipeline(RareGrouper(["uf"]), "passthrough"))
    pipeline.fit(X, raregrouper__codigos=codigos)
    assert set(pipeline.transform(X)["uf"]) == {"SP", "outras"}


def test_recencia_ordena_pelos_dias_e_da_probabilidade_isotonica() -> None:
    rng = np.random.default_rng(0)
    dias = rng.integers(0, 366, 500).astype(float)
    y = (rng.random(500) < dias / 366).astype(int)
    X = pd.DataFrame({"outra": rng.random(500), "dias_desde_ultima_compra": dias})

    modelo = Recencia().fit(X, y)

    assert modelo.classes_.tolist() == [0, 1]
    assert modelo.decision_function(X).tolist() == dias.tolist()
    prob = modelo.predict_proba(X)
    assert prob.shape == (500, 2)
    assert prob.sum(axis=1) == pytest.approx(1)
    assert (np.diff(prob[np.argsort(dias), 1]) >= 0).all()
    assert prob[:, 1] == pytest.approx(IsotonicRegression().fit(dias, y).predict(dias))

    # Fora do intervalo do treino, repete a probabilidade do extremo.
    fora = pd.DataFrame({"dias_desde_ultima_compra": [-1.0, 9999.0]})
    assert modelo.predict_proba(fora)[:, 1] == pytest.approx([prob[:, 1].min(), prob[:, 1].max()])


def test_recencia_aceita_o_calibrador_sigmoide() -> None:
    # A recência pode vencer a escolha e então passa pela mesma recalibração (MOD-04).
    rng = np.random.default_rng(1)
    X = pd.DataFrame({"dias_desde_ultima_compra": rng.integers(0, 366, 500)})
    y = (rng.random(500) < X["dias_desde_ultima_compra"] / 366).astype(int)
    modelo = Recencia().fit(X, y)

    calibrado = CalibratedClassifierCV(FrozenEstimator(modelo), method="sigmoid").fit(X, y)

    prob = calibrado.predict_proba(X)[:, 1]
    assert ((prob > 0) & (prob < 1)).all()
    assert (np.diff(prob[np.argsort(X["dias_desde_ultima_compra"])]) >= 0).all()
    assert modelo.predict(X).tolist() == (modelo.predict_proba(X)[:, 1] > 0.5).astype(int).tolist()


def base_treino(n: int = 1200) -> tuple[pd.DataFrame, np.ndarray, list[str]]:
    """X com as 21 variáveis, vazios em adesão, UF e profissão, e monetários de -2 a 2."""
    rng = np.random.default_rng(0)
    X = pd.DataFrame({c: rng.integers(0, 300, n).astype(float) for c in CONTAGENS})
    for coluna in MONETARIAS:
        X[coluna] = np.tile([-2.0, -1.0, 0.0, 1.0, 2.0], n // 5)
    for coluna in FRACOES:
        X[coluna] = rng.random(n)
    X["uf"] = rng.choice(["SP", "RJ", "AC"], n, p=[0.6, 0.35, 0.05]).astype(object)
    X["profissao"] = rng.choice(["Médico", "Ator"], n).astype(object)
    X.loc[::10, ["dias_desde_adesao"]] = np.nan
    X.loc[::20, ["uf", "profissao"]] = None
    y = (rng.random(n) < X["dias_desde_ultima_compra"] / 300).astype(int).to_numpy()
    return X[list(FEATURES)], y, [f"investidor-{i}" for i in range(n)]


def test_grupos_de_colunas_cobrem_as_variaveis_uma_vez() -> None:
    assert sorted([*CONTAGENS, *MONETARIAS, *FRACOES, *CATEGORICAS]) == sorted(FEATURES)
    transformadores = build_logreg(42).named_steps["colunas"].transformers
    assert sorted(c for _, _, colunas in transformadores for c in colunas) == sorted(FEATURES)


@pytest.mark.parametrize("nome", CANDIDATOS)
def test_candidatos_ajustam_e_preveem_sem_codigos(nome: str) -> None:
    X, y, codigos = base_treino()
    modelo = construir_modelo(nome, seed=42)
    modelo.fit(X, y, **({} if nome == "recencia" else {"raras__codigos": codigos}))
    novo = X.head(3).copy()
    novo["profissao"] = [None, "Profissão nova", "Ator"]
    novo["uf"] = [None, "ZZ", "SP"]
    novo["dias_desde_adesao"] = [np.nan, 10.0, 20.0]

    prob = modelo.predict_proba(novo)[:, 1]

    assert ((prob >= 0) & (prob <= 1)).all()
    esperado = novo["dias_desde_ultima_compra"] if nome == "recencia" else prob
    assert ranking(modelo, novo).tolist() == esperado.tolist()
    assert b"investidor-" not in pickle.dumps(modelo)


def test_signed_log1p_preserva_sinal_zero_e_ausencia() -> None:
    resultado = signed_log1p(np.array([-2.0, -1.0, 0.0, 1.0, 2.0, np.nan]))
    esperado = [-math.log(3), -math.log(2), 0, math.log(2), math.log(3), math.nan]
    assert resultado == pytest.approx(esperado, nan_ok=True)


def test_logistica_transforma_monetarios_negativos_sem_trata_los_como_ausentes() -> None:
    X, y, codigos = base_treino()
    # Só uma coluna monetária tem ausência: a mediana dela é 0, o valor do meio.
    X.loc[X.index[2::5][:50], "valor_saidas_12m"] = np.nan
    modelo = build_logreg(42).fit(X, y, raras__codigos=codigos)

    colunas = modelo.named_steps["colunas"]
    transformado = colunas.transform(modelo.named_steps["raras"].transform(X))
    assert np.isfinite(transformado).all()
    monetarias = colunas.named_transformers_["monetarias"]
    assert monetarias.named_steps["simpleimputer"].indicator_.features_.tolist() == [3]
    # Antes da escala, cada coluna é o logaritmo com sinal; o indicador vem no fim.
    passos = monetarias[:-1].transform(X[list(MONETARIAS)])
    logaritmo = [-math.log(3), -math.log(2), 0, math.log(2), math.log(3)]
    for i in range(5):
        assert passos[:5, i] == pytest.approx(logaritmo)
    assert passos[:, 5].sum() == 50
    contagens = colunas.named_transformers_["contagens"].named_steps["simpleimputer"]
    assert contagens.statistics_[0] == pytest.approx(
        np.log1p(X["dias_desde_ultima_compra"]).median()
    )


def test_ajuste_repetido_da_a_mesma_previsao() -> None:
    X, y, codigos = base_treino()
    for nome in ("logistica", "hgb_15_0.1"):
        primeira, segunda = (
            construir_modelo(nome, 42).fit(X, y, raras__codigos=codigos).predict_proba(X)
            for _ in range(2)
        )
        assert primeira.tolist() == segunda.tolist(), nome


def test_boosting_ajusta_com_300_profissoes() -> None:
    contagens = {f"p{i:03d}": 100 for i in range(300)}
    profissoes, codigos = linhas("profissao", contagens)
    X = pd.DataFrame(0.0, index=profissoes.index, columns=list(FEATURES)).astype(
        dict.fromkeys(CATEGORICAS, object)
    )
    X["uf"], X["profissao"] = "SP", profissoes["profissao"]
    y = (profissoes["profissao"] < "p150").astype(int).to_numpy()

    modelo = build_hgb(0.1, 15, 42).fit(X, y, raras__codigos=codigos)

    # A profissão é o único sinal, e p000 a p149 estão entre as retidas.
    assert modelo.predict_proba(X)[y == 1, 1].min() > modelo.predict_proba(X)[y == 0, 1].max()


@pytest.mark.parametrize(
    ("nome", "learning_rate", "max_leaf_nodes"),
    [
        ("hgb_15_0.05", 0.05, 15),
        ("hgb_15_0.1", 0.1, 15),
        ("hgb_31_0.05", 0.05, 31),
        ("hgb_31_0.1", 0.1, 31),
    ],
)
def test_boosting_recebe_os_parametros_do_seu_id(
    nome: str, learning_rate: float, max_leaf_nodes: int
) -> None:
    parametros = construir_modelo(nome, seed=7).named_steps["modelo"].get_params()
    esperado = {
        "learning_rate": learning_rate,
        "max_leaf_nodes": max_leaf_nodes,
        "categorical_features": "from_dtype",
        "max_iter": 300,
        "early_stopping": True,
        "random_state": 7,
    }
    assert {chave: parametros[chave] for chave in esperado} == esperado


def test_ordem_dos_candidatos_e_parametros_da_logistica() -> None:
    assert CANDIDATOS == (
        "recencia", "logistica", "hgb_15_0.05", "hgb_15_0.1", "hgb_31_0.05", "hgb_31_0.1",
    )  # fmt: skip
    parametros = build_logreg(7).named_steps["modelo"].get_params()
    assert (parametros["max_iter"], parametros["random_state"]) == (1000, 7)


@pytest.mark.parametrize(
    ("pr_auc", "esperado"),
    [
        ({"logistica": 0.398, "hgb_15_0.05": 0.400}, "logistica"),
        ({"logistica": 0.390, "hgb_15_0.05": 0.400}, "hgb_15_0.05"),
        ({"logistica": 0.395, "hgb_15_0.05": 0.400}, "hgb_15_0.05"),
        ({"logistica": 0.39501, "hgb_15_0.05": 0.400}, "logistica"),
        # A diferença é de 0,005, mas o ponto flutuante a dá como menor.
        ({"logistica": 0.339, "hgb_15_0.05": 0.344}, "hgb_15_0.05"),
        # A ordem de chegada não importa, só a de simplicidade.
        ({"hgb_31_0.1": 0.402, "logistica": 0.400, "recencia": 0.398}, "recencia"),
        ({"hgb_31_0.1": 0.402, "logistica": 0.400}, "logistica"),
        ({"recencia": 0.3, "logistica": 0.410, "hgb_31_0.1": 0.402}, "logistica"),
        ({"hgb_31_0.1": 0.402, "hgb_15_0.1": 0.398, "hgb_15_0.05": 0.396}, "hgb_15_0.1"),
    ],
)
def test_selecionar_prefere_o_mais_simples_dentro_da_tolerancia(
    pr_auc: dict[str, float], esperado: str
) -> None:
    assert selecionar(pr_auc) == esperado


def contexto_completo() -> dict[str, object]:
    calibrador = CalibratedClassifierCV(FrozenEstimator(build_logreg(42)), method="sigmoid")
    return {
        "dados": [["operacoes", "id-1", "a" * 64], ["cadastro", "id-2", "b" * 64]],
        "amostra": {"pct": 10, "sal": "projeto-a"},
        "cortes": [{"data": "2026-05-31", "papel": "teste"}],
        "meses_historico_vencimentos": 17,
        "features": list(FEATURES),
        "pipeline": {etapa: versao_etapa(etapa) for etapa in ("carga", "base", "modelagem")},
        "modelos": {
            nome: {"estimador": configuracao(construir_modelo(nome, 42)), "calibrador": None}
            for nome in ("recencia", "hgb_15_0.1")
        }
        | {
            "logistica": {
                "estimador": configuracao(build_logreg(42)),
                "calibrador": configuracao(calibrador),
            }
        },
        "escolhido": "logistica",
        "concorrente": "logistica",
    }


def test_impressao_nao_depende_da_ordem_das_chaves_nem_dos_recursos() -> None:
    contexto = contexto_completo()
    invertido = dict(reversed(contexto.items()))
    invertido["dados"] = contexto["dados"][::-1]
    invertido["modelos"] = dict(reversed(contexto["modelos"].items()))
    assert impressao(invertido) == impressao(contexto)
    assert len(impressao(contexto)) == 64
    # O registro guarda o contexto em JSON: a volta do arquivo dá a mesma identidade.
    assert impressao(json.loads(json.dumps(contexto))) == impressao(contexto)


def _trocar(*caminho: object, valor: object) -> Callable[[dict], None]:
    def alterar(contexto: dict) -> None:
        *pais, ultimo = caminho
        for chave in pais:
            contexto = contexto[chave]
        assert contexto[ultimo] != valor
        contexto[ultimo] = valor

    return alterar


@pytest.mark.parametrize(
    "alterar",
    [
        _trocar("dados", 0, 2, valor="c" * 64),
        _trocar("amostra", "pct", valor=20),
        _trocar("amostra", "sal", valor="outro"),
        _trocar("cortes", 0, "data", valor="2026-04-30"),
        _trocar("meses_historico_vencimentos", valor=16),
        _trocar("features", valor=[*FEATURES[1:], FEATURES[0]]),
        _trocar("pipeline", "carga", valor="0" * 64),
        _trocar("pipeline", "base", valor="0" * 64),
        _trocar("pipeline", "modelagem", valor="0" * 64),
        _trocar("escolhido", valor="recencia"),
        _trocar("concorrente", valor="hgb_15_0.1"),
        _trocar("modelos", "logistica", "calibrador", valor=None),
        _trocar(
            "modelos",
            "logistica",
            "estimador",
            valor=configuracao(construir_modelo("logistica", 7)),
        ),
        # Modelos não escolhidos também contam.
        _trocar(
            "modelos", "recencia", "estimador", valor=configuracao(Recencia(out_of_bounds="nan"))
        ),
        _trocar("modelos", "hgb_15_0.1", "estimador", valor=configuracao(build_hgb(0.1, 31, 42))),
        _trocar("modelos", "hgb_15_0.1", "estimador", valor=configuracao(build_hgb(0.1, 15, 7))),
    ],
)
def test_impressao_muda_com_cada_campo_do_contexto(alterar: Callable[[dict], None]) -> None:
    contexto = contexto_completo()
    alterado = deepcopy(contexto)
    alterar(alterado)
    assert impressao(alterado) != impressao(contexto)


def test_configuracao_traz_parametros_e_funcoes_sem_o_que_foi_aprendido() -> None:
    X, y, codigos = base_treino()
    modelo = build_logreg(42)
    antes = configuracao(modelo)
    assert configuracao(modelo.fit(X, y, raras__codigos=codigos)) == antes

    texto = json.dumps(antes)
    for trecho in (
        '"projeto_a.modelos.signed_log1p"',
        '"numpy.log1p"',
        '"min_count": 100',
        '"max_categories": 250',
        '"random_state": 42',
        '"max_iter": 1000',
        '"n_splits": 5',
    ):
        assert trecho in texto
    with pytest.raises(TypeError, match="object"):
        configuracao(object())


@pytest.mark.parametrize(
    "arquivo",
    ["modelos.py", "avaliacao.py", "treino.py", "avaliacao_teste.py", "privacidade.py"],
)
def test_codigo_de_calculo_muda_a_versao_da_modelagem(copia: Path, arquivo: str) -> None:
    antes = versao_etapa("modelagem")
    with (copia / "src/projeto_a" / arquivo).open("a", encoding="utf-8") as saida:
        saida.write("\nALTERADO = 1\n")
    assert versao_etapa("modelagem") != antes


def test_versao_da_modelagem_segue_dependencias_e_ignora_o_resto(copia: Path) -> None:
    antes = versao_etapa("modelagem")
    ignorados = ("README.md", "pyproject.toml", "src/projeto_a/__main__.py", "sql/120_rfv.sql")
    for arquivo in ignorados:
        (copia / arquivo).write_text("alterado", encoding="utf-8")
    (copia / "src/projeto_a/figuras.py").write_text("NOVO = 1", encoding="utf-8")
    modelos = copia / "src/projeto_a/modelos.py"
    conteudo = modelos.read_bytes().replace(b"\r\n", b"\n")
    for fim in (b"\n", b"\r\n"):
        modelos.write_bytes(conteudo.replace(b"\n", fim))
        assert versao_etapa("modelagem") == antes
    with (copia / "uv.lock").open("a", encoding="utf-8") as saida:
        saida.write("\n# alterado\n")
    assert versao_etapa("modelagem") != antes
