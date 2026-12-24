"""Validação refeita com alvos de 3, 6 e 12 meses (comando `sensibilidade`).

Análise descritiva: nada é escolhido, calibrado ou salvo, e o corte de teste nunca é lido.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection

from projeto_a import cortes, variaveis
from projeto_a.avaliacao_teste import (
    COLUNAS_VALIDACAO,
    DivergenciaReproducao,
    conferir_reproducao,
    ler_referencia,
)
from projeto_a.config import CODIGO_COMPRA, SEED
from projeto_a.congelado import carregar_avaliado
from projeto_a.cortes import Corte, montar_cortes
from projeto_a.db import executar_sql
from projeto_a.modelos import CANDIDATOS, ranking
from projeto_a.treino import _descrever, _medir, ajustar, entradas, gravar_tabela
from projeto_a.versoes import VersaoError

JANELAS = (3, 6, 12)
RELATORIO = "sensibilidade_janela.csv"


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


def ler_proximas(conn: Connection, janelas: Iterable[Janela]) -> pd.DataFrame:
    """Primeira compra depois de cada corte, até o maior fim de alvo em que ele é usado."""
    limites: dict[date, date] = {}
    for janela in janelas:
        for corte in (*janela.treinos, janela.validacao):
            limites[corte.data] = max(corte.fim_alvo, limites.get(corte.data, corte.fim_alvo))
    linhas = executar_sql(
        conn,
        "200_proxima_compra.sql",
        {"cortes": list(limites), "limites": list(limites.values()), "compra": CODIGO_COMPRA},
    )
    return pd.DataFrame(linhas.all(), columns=list(linhas.keys()))


def _conferir_seis_meses(tabela: pd.DataFrame, validacao_csv: Path) -> None:
    """As linhas de 6 meses precisam ser as seis de `validacao.csv`, dentro da tolerância."""
    seis = tabela.loc[tabela["janela_meses"] == 6, list(COLUNAS_VALIDACAO)]
    atual = [
        {c: None if pd.isna(v) else v for c, v in linha.items()}
        for linha in seis.to_dict("records")
    ]
    try:
        conferir_reproducao(ler_referencia(validacao_csv, COLUNAS_VALIDACAO), atual, "validação")
    except DivergenciaReproducao:
        # A mensagem original sugere outra avaliação do teste, que aqui não resolveria nada.
        raise DivergenciaReproducao(
            f"As linhas de 6 meses não reproduzem {validacao_csv}: nada foi publicado. Confira se "
            "o arquivo foi alterado ou se o ambiente mudou desde o treino."
        ) from None


def rodar_sensibilidade(conn: Connection, models_dir: Path, reports_dir: Path) -> list[Path]:
    """Publica as 18 linhas, se a avaliação está concluída e as de 6 meses se reproduzem."""
    avaliado = carregar_avaliado(conn, models_dir, reports_dir)
    inicio = date.fromisoformat(avaliado.contexto["inicio_cobertura"])
    janelas = montar_janelas(cortes.CORTE_TESTE, inicio)
    base = variaveis.ler_base(conn, ["treino", "validacao"])
    tabela = comparar_janelas(base, ler_proximas(conn, janelas), janelas)
    _conferir_seis_meses(tabela, reports_dir / "validacao.csv")
    if variaveis.exigir_base_atual(conn) != avaliado.metadados:
        raise VersaoError("A base mudou durante a análise: rode `sensibilidade` de novo.")
    destino = reports_dir / RELATORIO
    gravar_tabela(tabela, destino)
    return [destino]
