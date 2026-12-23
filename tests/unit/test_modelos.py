import pickle

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.isotonic import IsotonicRegression
from sklearn.pipeline import make_pipeline

from projeto_a.modelos import RareGrouper, Recencia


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
