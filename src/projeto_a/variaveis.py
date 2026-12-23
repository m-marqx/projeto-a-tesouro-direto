"""População, alvo e variáveis por corte, calculados em SQL (sql/1xx)."""

import csv
import json
import logging
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Connection, text

from projeto_a import cortes
from projeto_a.config import CODIGO_COMPRA
from projeto_a.cortes import Corte, exigir_carga_atual, gravar_cortes, ler_metadados
from projeto_a.db import CargaError, executar_sql
from projeto_a.privacidade import suprimir_grupo
from projeto_a.versoes import VersaoError, exigir_versao, versao_etapa

log = logging.getLogger(__name__)

# SQL → tabela que ele cria, na ordem de execução.
TABELAS = {
    "110_populacao_alvo.sql": "populacao",
    "120_rfv.sql": "rfv",
    "121_diversidade_saidas_canal.sql": "diversidade_saidas_canal",
    "122_vencimentos.sql": "vencimentos",
    "123_relacionamento_perfil.sql": "relacionamento_perfil",
    "130_base_modelo.sql": "base_modelo",
    "140_auditoria.sql": "auditoria_cortes",
}

FEATURES = (
    "dias_desde_ultima_compra",
    "n_dias_compra_3m",
    "n_dias_compra_6m",
    "n_dias_compra_12m",
    "valor_compras_3m",
    "valor_compras_6m",
    "valor_compras_12m",
    "n_tipos_titulo_12m",
    "part_selic_12m",
    "part_prefixado_12m",
    "part_ipca_12m",
    "part_ntnb1_12m",
    "part_outros_12m",
    "n_dias_saida_12m",
    "valor_saidas_12m",
    "prop_homebroker_12m",
    "valor_a_vencer_6m",
    "dias_desde_adesao",
    "n_instituicoes",
    "uf",
    "profissao",
)
CATEGORICAS = ("uf", "profissao")
# Fotografias da data da extração, atributos da auditoria e o próprio alvo (AD-006).
PROIBIDAS = frozenset(
    {
        "situacao_conta",
        "operou_12m",
        "idade",
        "genero",
        "estado_civil",
        "cidade",
        "pais",
        "faixa_etaria",
        "regiao",
        "alvo",
    }
)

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


class LeakageError(Exception):
    """Uma coluna proibida entraria no modelo."""


def checar_colunas(colunas: Iterable[str]) -> None:
    """Levanta `LeakageError` se alguma das `colunas` não pode entrar no modelo."""
    if proibidas := sorted(PROIBIDAS.intersection(colunas)):
        raise LeakageError(f"Colunas proibidas no modelo (AD-006): {', '.join(proibidas)}")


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


def _contexto(carga: Mapping[str, Any]) -> dict[str, Any]:
    """Tudo que identifica a base além do código, já no formato em que o JSON volta do banco."""
    contexto = {
        "carga": carga,
        "cortes": [asdict(corte) for corte in cortes.CORTES],
        "meses_historico_vencimentos": cortes.CORTES[0].meses_historico_vencimentos,
        "codigo_compra": CODIGO_COMPRA,
        "features": FEATURES,
    }
    return json.loads(json.dumps(contexto, default=str))


def construir(conn: Connection) -> None:
    """Recria todas as tabelas derivadas e publica os metadados `base` só no sucesso.

    Até a validação da carga, nada muda no banco. Uma falha depois dela deixa a base sem
    metadados, e `exigir_base_atual` a recusa.
    """
    versao = versao_etapa("base")
    carga = exigir_carga_atual(conn)
    if not conn.scalar(
        text("SELECT EXISTS (SELECT FROM operacoes) AND EXISTS (SELECT FROM entidades)")
    ):
        raise CargaError("operacoes ou entidades vazia: rode `python -m projeto_a carregar`.")

    conn.execute(text("DELETE FROM metadados_pipeline WHERE etapa = 'base'"))
    conn.commit()
    gravar_cortes(conn)
    conn.commit()
    criar_tabelas(conn)

    if exigir_carga_atual(conn) != carga:
        raise VersaoError("A carga mudou durante a construção: rode `variaveis` de novo.")
    exigir_versao("base", versao)
    conteudo = {**_contexto(carga), "versao_base": versao}
    conn.execute(
        text("INSERT INTO metadados_pipeline VALUES ('base', CAST(:conteudo AS jsonb))"),
        {"conteudo": json.dumps(conteudo, ensure_ascii=False)},
    )
    conn.commit()


def exigir_base_atual(conn: Connection) -> dict[str, Any]:
    """Metadados da base, se ela veio da carga, do código e do calendário atuais.

    O erro pede a primeira etapa a refazer: `carregar` ou `variaveis` (AD-010).
    """
    carga = exigir_carga_atual(conn)
    base = ler_metadados(conn, "base") or {}
    exigir_versao("base", base.get("versao_base"))
    for chave, esperado in _contexto(carga).items():
        if base.get(chave) != esperado:
            raise VersaoError(
                f"A base foi construída com outro valor de {chave!r}: "
                "rode `python -m projeto_a variaveis` de novo."
            )
    return base


def ler_base(conn: Connection, papeis: Sequence[str]) -> pd.DataFrame:
    """Linhas de `base_modelo` dos `papeis`, por corte e código, com as numéricas em float64."""
    colunas = ", ".join(c if c in CATEGORICAS else f"{c}::float8 AS {c}" for c in FEATURES)
    return pd.read_sql(
        text(
            f"SELECT corte, papel, codigo_investidor, alvo, {colunas} FROM base_modelo"
            ' WHERE papel = ANY(:papeis) ORDER BY corte, codigo_investidor COLLATE "C"'
        ),
        conn,
        params={"papeis": list(papeis)},
        dtype={c: "float64" for c in FEATURES if c not in CATEGORICAS},
    )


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
