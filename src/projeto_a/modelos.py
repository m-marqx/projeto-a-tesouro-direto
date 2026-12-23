"""Modelos candidatos com a mesma interface do scikit-learn."""

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any, Self

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import (
    FunctionTransformer,
    OneHotEncoder,
    StandardScaler,
    TargetEncoder,
)

from projeto_a.privacidade import MIN_GRUPO
from projeto_a.variaveis import CATEGORICAS

IGNORADA = "ignorada"
OUTRAS = "outras"

CONTAGENS = (
    "dias_desde_ultima_compra",
    "n_dias_compra_3m",
    "n_dias_compra_6m",
    "n_dias_compra_12m",
    "n_tipos_titulo_12m",
    "n_dias_saida_12m",
    "dias_desde_adesao",
    "n_instituicoes",
)
MONETARIAS = (
    "valor_compras_3m",
    "valor_compras_6m",
    "valor_compras_12m",
    "valor_saidas_12m",
    "valor_a_vencer_6m",
)
FRACOES = (
    "part_selic_12m",
    "part_prefixado_12m",
    "part_ipca_12m",
    "part_ntnb1_12m",
    "part_outros_12m",
    "prop_homebroker_12m",
)

# id → (learning_rate, max_leaf_nodes)
BOOSTINGS = {
    "hgb_15_0.05": (0.05, 15),
    "hgb_15_0.1": (0.1, 15),
    "hgb_31_0.05": (0.05, 31),
    "hgb_31_0.1": (0.1, 31),
}
# Do mais simples ao mais complexo: a ordem decide os empates em `selecionar`.
CANDIDATOS = ("recencia", "logistica", *BOOSTINGS)


class RareGrouper(TransformerMixin, BaseEstimator):
    """Troca categorias raras ou inéditas por `outras` e vazios por `ignorada`.

    Retém até `max_categories` categorias por coluna com pelo menos `min_count` investidores
    distintos no ajuste, das mais frequentes às menos e, no empate, por nome.
    """

    def __init__(
        self, colunas: Sequence[str], min_count: int = MIN_GRUPO, max_categories: int = 250
    ) -> None:
        self.colunas = colunas
        self.min_count = min_count
        self.max_categories = max_categories

    def fit(self, X: pd.DataFrame, y: object = None, *, codigos: Sequence[str]) -> Self:
        """Conta os `codigos`, alinhados às linhas de `X`; só os nomes retidos ficam salvos."""
        self.categorias_ = {}
        for coluna in self.colunas:
            pares = pd.DataFrame(
                {"categoria": X[coluna].to_numpy(), "codigo": np.asarray(codigos)}
            ).drop_duplicates()
            contagem = pares["categoria"].value_counts().drop([IGNORADA, OUTRAS], errors="ignore")
            contagem = contagem[contagem >= self.min_count]
            retidas = sorted(contagem.index, key=lambda nome: (-contagem[nome], nome))
            self.categorias_[coluna] = [*retidas[: self.max_categories], IGNORADA, OUTRAS]
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        X = X.copy()
        for coluna, niveis in self.categorias_.items():
            valores = X[coluna].astype(object)
            valores = valores.where(valores.notna(), IGNORADA)
            X[coluna] = valores.where(valores.isin(niveis), OUTRAS).astype(
                pd.CategoricalDtype(niveis)
            )
        return X


class Recencia(ClassifierMixin, BaseEstimator):
    """Regra atual: quem está há mais dias sem comprar tem mais risco de parar."""

    def __init__(self, increasing: bool = True, out_of_bounds: str = "clip") -> None:
        self.increasing = increasing
        self.out_of_bounds = out_of_bounds

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> Self:
        self.classes_ = np.unique(y)
        self.isotonica_ = IsotonicRegression(
            increasing=self.increasing, out_of_bounds=self.out_of_bounds
        ).fit(self.decision_function(X), y)
        return self

    def decision_function(self, X: pd.DataFrame) -> np.ndarray:
        """Dias sem comprar: a isotônica criaria empates na ordenação."""
        return X["dias_desde_ultima_compra"].to_numpy(dtype=float)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        positiva = self.isotonica_.predict(self.decision_function(X))
        return np.column_stack([1 - positiva, positiva])

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Classe mais provável; o `CalibratedClassifierCV` só aceita estimador com `predict`."""
        return self.classes_[self.predict_proba(X).argmax(axis=1)]


def signed_log1p(x: np.ndarray) -> np.ndarray:
    """`log1p` do módulo com o sinal original: aceita os valores negativos da carga."""
    return np.sign(x) * np.log1p(np.abs(x))


def build_logreg(seed: int) -> Pipeline:
    def numericas(transformacao: object) -> Pipeline:
        return make_pipeline(
            FunctionTransformer(transformacao),
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
        )

    # O padrão do TargetEncoder embaralha as dobras sem semente: cada ajuste daria um modelo.
    dobras = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    colunas = ColumnTransformer(
        [
            ("contagens", numericas(np.log1p), list(CONTAGENS)),
            ("monetarias", numericas(signed_log1p), list(MONETARIAS)),
            ("fracoes", StandardScaler(), list(FRACOES)),
            ("uf", OneHotEncoder(handle_unknown="ignore"), ["uf"]),
            ("profissao", TargetEncoder(cv=dobras), ["profissao"]),
        ]
    )
    return Pipeline(
        [
            ("raras", RareGrouper(CATEGORICAS)),
            ("colunas", colunas),
            ("modelo", LogisticRegression(max_iter=1000, random_state=seed)),
        ]
    )


def build_hgb(learning_rate: float, max_leaf_nodes: int, seed: int) -> Pipeline:
    modelo = HistGradientBoostingClassifier(
        learning_rate=learning_rate,
        max_leaf_nodes=max_leaf_nodes,
        categorical_features="from_dtype",
        max_iter=300,
        early_stopping=True,
        random_state=seed,
    )
    return Pipeline([("raras", RareGrouper(CATEGORICAS)), ("modelo", modelo)])


def construir_modelo(nome: str, seed: int) -> Recencia | Pipeline:
    """Candidato de `CANDIDATOS`, sem ajuste."""
    if nome == "recencia":
        return Recencia()
    if nome == "logistica":
        return build_logreg(seed)
    learning_rate, max_leaf_nodes = BOOSTINGS[nome]
    return build_hgb(learning_rate, max_leaf_nodes, seed)


def selecionar(pr_auc: Mapping[str, float], tol: float = 0.005) -> str:
    """O candidato mais simples com PR-AUC a menos de `tol` do máximo."""
    maximo = max(pr_auc.values())
    # Arredondar tira o erro de ponto flutuante: 0,400 − 0,395 é uma diferença de 0,005.
    return next(c for c in CANDIDATOS if c in pr_auc and round(maximo - pr_auc[c], 12) < tol)


def ranking(modelo: BaseEstimator, X: pd.DataFrame) -> np.ndarray:
    """Escore de ordenação: dias na recência e probabilidade nos demais."""
    if isinstance(modelo, Recencia):
        return modelo.decision_function(X)
    return modelo.predict_proba(X)[:, 1]


def configuracao(valor: object) -> Any:  # noqa: ANN401
    """Parâmetros efetivos de um estimador em primitivas JSON, sem nada do que foi aprendido."""
    if isinstance(valor, float) and math.isnan(valor):
        return "nan"
    if valor is None or isinstance(valor, bool | int | float | str):
        return valor
    if isinstance(valor, Mapping):
        return {str(chave): configuracao(v) for chave, v in valor.items()}
    if isinstance(valor, list | tuple):
        return [configuracao(v) for v in valor]
    if isinstance(valor, np.ufunc):
        return f"numpy.{valor.__name__}"
    if isinstance(valor, type) or hasattr(valor, "__qualname__"):
        return f"{valor.__module__}.{valor.__qualname__}"
    if isinstance(valor, BaseEstimator):
        parametros = valor.get_params(deep=False)
    elif isinstance(valor, StratifiedKFold):
        parametros = vars(valor)
    else:
        raise TypeError(f"Parâmetro sem representação estável: {type(valor).__name__}")
    return {"classe": configuracao(type(valor)), "parametros": configuracao(parametros)}


def impressao(contexto: Mapping[str, object]) -> str:
    """sha256 do contexto da avaliação em JSON canônico (AD-010).

    A ordem de `dados`, os arquivos carregados, não conta; a das demais listas, sim.
    """
    canonico = {**contexto, "dados": sorted(contexto["dados"])}
    texto = json.dumps(
        canonico, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()
