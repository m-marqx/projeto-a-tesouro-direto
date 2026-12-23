"""Modelos candidatos com a mesma interface do scikit-learn."""

from collections.abc import Sequence
from typing import Self

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin
from sklearn.isotonic import IsotonicRegression

from projeto_a.privacidade import MIN_GRUPO

IGNORADA = "ignorada"
OUTRAS = "outras"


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

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> Self:
        self.classes_ = np.unique(y)
        self.isotonica_ = IsotonicRegression(increasing=True, out_of_bounds="clip").fit(
            self.decision_function(X), y
        )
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
