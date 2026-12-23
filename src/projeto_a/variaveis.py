"""População, alvo e variáveis por corte, calculados em SQL (sql/1xx)."""

import csv
import logging
import time
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, text

from projeto_a import cortes
from projeto_a.config import CODIGO_COMPRA
from projeto_a.cortes import Corte
from projeto_a.db import executar_sql
from projeto_a.privacidade import suprimir_grupo

log = logging.getLogger(__name__)

# SQL → tabela que ele cria, na ordem de execução.
TABELAS = {
    "110_populacao_alvo.sql": "populacao",
    "120_rfv.sql": "rfv",
    "121_diversidade_saidas_canal.sql": "diversidade_saidas_canal",
    "122_vencimentos.sql": "vencimentos",
    "123_relacionamento_perfil.sql": "relacionamento_perfil",
    "140_auditoria.sql": "auditoria_cortes",
}

COLUNAS_POPULACAO = (
    "corte",
    "papel",
    "estado_alvo",
    "n_populacao",
    "suprimido_pf",
    "abandonos",
    "taxa_abandono",
    "n_pj",
    "n_sem_cadastro",
    "suprimido_sem_cadastro",
    "taxa_abandono_sem_cadastro",
)


def criar_tabelas(conn: Connection) -> None:
    """Recria cada tabela derivada na sua própria transação: uma falha preserva a anterior."""
    for arquivo, tabela in TABELAS.items():
        inicio = time.perf_counter()
        log.info("%s: criando %s", arquivo, tabela)
        conn.execute(text(f"DROP TABLE IF EXISTS {tabela}"))
        executar_sql(conn, arquivo, {"compra": CODIGO_COMPRA})
        conn.execute(text(f"ALTER TABLE {tabela} ADD PRIMARY KEY (corte, codigo_investidor)"))
        conn.execute(text(f"ANALYZE {tabela}"))
        linhas = conn.scalar(text(f"SELECT count(*) FROM {tabela}"))
        conn.commit()
        log.info("%s: %d linhas, %.1f s", tabela, linhas, time.perf_counter() - inicio)


def gravar_csv(
    caminho: Path, colunas: Sequence[str], linhas: Iterable[Mapping[str, object]]
) -> None:
    """Grava o CSV inteiro ou nada. None e NaN viram campo vazio."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    parcial = caminho.with_name(caminho.name + ".part")
    try:
        with parcial.open("w", encoding="utf-8", newline="") as arquivo:
            saida = csv.DictWriter(arquivo, colunas, lineterminator="\n")
            saida.writeheader()
            for linha in linhas:
                saida.writerow({c: None if pd.isna(v) else v for c, v in linha.items()})
        parcial.replace(caminho)
    finally:
        parcial.unlink(missing_ok=True)


def _compradores_fora(conn: Connection, papeis: list[str]) -> dict[tuple[object, str], tuple]:
    """(n, abandonos) por (corte, grupo); abandonos só dos sem cadastro nos `papeis` dados."""
    linhas = executar_sql(
        conn, "111_compradores_fora.sql", {"compra": CODIGO_COMPRA, "papeis": papeis}
    )
    return {(linha.corte, linha.grupo): (linha.n, linha.abandonos) for linha in linhas}


def _linha_populacao(
    corte: Corte,
    estado_alvo: str,
    n: int,
    abandonos: int | None,
    fora: Mapping[tuple[object, str], tuple],
) -> dict[str, object]:
    """Linha do CSV com as métricas dos grupos pequenos ou pendentes vazias (AD-008, ALV-03)."""
    n_sem_cadastro, abandonos_sem_cadastro = fora.get((corte.data, "sem_cadastro"), (0, None))
    suprimido_pf, suprimido_sem = suprimir_grupo(n), suprimir_grupo(n_sem_cadastro)
    if suprimido_pf or estado_alvo == "pendente":
        abandonos = None
    if suprimido_sem or estado_alvo == "pendente":
        abandonos_sem_cadastro = None
    return {
        "corte": corte.data,
        "papel": corte.papel,
        "estado_alvo": estado_alvo,
        "n_populacao": n,
        "suprimido_pf": suprimido_pf,
        "abandonos": abandonos,
        "taxa_abandono": None if abandonos is None else round(abandonos / n, 4),
        "n_pj": fora.get((corte.data, "pj"), (0, None))[0],
        "n_sem_cadastro": n_sem_cadastro,
        "suprimido_sem_cadastro": suprimido_sem,
        "taxa_abandono_sem_cadastro": (
            None
            if abandonos_sem_cadastro is None
            else round(abandonos_sem_cadastro / n_sem_cadastro, 4)
        ),
    }


def gravar_populacao(conn: Connection, caminho: Path) -> None:
    """Contagens dos cinco cortes e abandonos de treino e validação.

    No corte de teste o alvo não é agregado nem no banco: só `avaliar-teste` completa a linha.
    """
    populacao = {
        linha.corte: (linha.n, linha.abandonos)
        for linha in conn.execute(
            text(
                "SELECT corte, count(*) AS n, sum(alvo) FILTER (WHERE papel <> 'teste')"
                " AS abandonos FROM populacao GROUP BY corte"
            )
        )
    }
    fora = _compradores_fora(conn, ["treino", "validacao"])
    linhas = []
    for corte in cortes.CORTES:
        estado = "pendente" if corte.papel == "teste" else "disponivel"
        n, abandonos = populacao.get(corte.data, (0, None))
        linhas.append(_linha_populacao(corte, estado, n, abandonos, fora))
    gravar_csv(caminho, COLUNAS_POPULACAO, linhas)


def completar_populacao_teste(conn: Connection, pontuacao: pd.DataFrame, caminho: Path) -> None:
    """Troca em `caminho` só a linha de teste, com os alvos de `pontuacao`.

    Uso exclusivo de `avaliar-teste`, depois das verificações do registro (AVA-01).
    """
    corte = next(c for c in cortes.CORTES if c.papel == "teste")
    fora = _compradores_fora(conn, ["teste"])
    avaliada = _linha_populacao(
        corte, "avaliado", len(pontuacao), int(pontuacao["alvo"].sum()), fora
    )
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        linhas = [
            avaliada if linha["papel"] == "teste" else linha for linha in csv.DictReader(arquivo)
        ]
    gravar_csv(caminho, COLUNAS_POPULACAO, linhas)
