"""Validação refeita com alvos de 3, 6 e 12 meses (comando `sensibilidade`).

Análise descritiva: nada é escolhido, calibrado ou salvo, e o corte de teste nunca é lido.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

import pandas as pd

from projeto_a import variaveis
from projeto_a.config import SEED
from projeto_a.cortes import Corte, montar_cortes
from projeto_a.modelos import CANDIDATOS, ranking
from projeto_a.treino import _descrever, _medir, ajustar, entradas

JANELAS = (3, 6, 12)


@dataclass(frozen=True)
class Janela:
    """Os cortes com o fim do alvo a `meses` deles. `treinos` são só os elegíveis."""

    meses: int
    treinos: tuple[Corte, ...]
    validacao: Corte
    sobrepoe_teste: bool


def montar_janelas(corte_teste: date, inicio_cobertura: date) -> tuple[Janela, ...]:
    """Uma janela por horizonte. Um treino cujo alvo passa da validação vazaria o avaliado."""
    janelas = []
    for meses in JANELAS:
        *treinos, validacao, teste = montar_cortes(
            corte_teste, meses_alvo=meses, inicio_cobertura=inicio_cobertura
        )
        janelas.append(
            Janela(
                meses=meses,
                treinos=tuple(c for c in treinos if c.fim_alvo <= validacao.data),
                validacao=validacao,
                # O alvo do teste começa depois do corte: terminar nele não sobrepõe.
                sobrepoe_teste=validacao.fim_alvo > teste.data,
            )
        )
    return tuple(janelas)


def rotular(base: pd.DataFrame, proximas: pd.DataFrame, janela: Janela) -> pd.DataFrame:
    """Treinos elegíveis e validação de `base` com `alvo = 1` se não há compra até o fim do alvo.

    `proximas` tem a primeira compra depois do corte de cada linha, ou vazio. As variáveis e a
    ordem das linhas são as de `base`.
    """
    fins = {c.data: c.fim_alvo for c in (*janela.treinos, janela.validacao)}
    linhas = base[base["corte"].isin(list(fins))].merge(
        proximas, how="left", on=["corte", "codigo_investidor"], validate="one_to_one"
    )
    compra = pd.to_datetime(linhas.pop("proxima_compra"))
    voltou = compra <= pd.to_datetime(linhas["corte"].map(fins))
    return linhas.assign(alvo=(~voltou).astype(int))


def comparar_janelas(
    base: pd.DataFrame, proximas: pd.DataFrame, janelas: Iterable[Janela], seed: int = SEED
) -> pd.DataFrame:
    """Métricas da validação por janela e candidato, sem calibrador e sem escolha."""
    variaveis.checar_colunas(variaveis.FEATURES)
    tabela = []
    for janela in janelas:
        linhas = rotular(base, proximas, janela)
        treino, validacao = (linhas[linhas["papel"] == p] for p in ("treino", "validacao"))
        X, y = entradas(validacao)
        for nome in CANDIDATOS:
            modelo = ajustar(nome, treino, seed)
            prob = modelo.predict_proba(X)[:, 1]
            tabela.append(
                {
                    "janela_meses": janela.meses,
                    "modelo": nome,
                    **_descrever(treino["corte"].unique(), y),
                    **_medir(y, ranking(modelo, X), prob, validacao["codigo_investidor"]),
                    "fim_alvo": janela.validacao.fim_alvo,
                    "sobrepoe_teste": janela.sobrepoe_teste,
                }
            )
    return pd.DataFrame(tabela)
