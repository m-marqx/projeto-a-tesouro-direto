"""Risco do último mês fechado, num schema próprio (comando `atualizar`).

A carga, as variáveis e o modelo são os do experimento, importados sem mudança (AD-015). O
`search_path` separa as tabelas: os nomes são os mesmos nos dois schemas.
"""

import json
import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import Connection, Engine, make_url, text

from projeto_a import carga, config, variaveis
from projeto_a.amostra import bucket
from projeto_a.avaliacao import ordenar
from projeto_a.config import CODIGO_COMPRA, DATASET_CADASTRO, get_database_url
from projeto_a.congelado import Avaliado, carregar_avaliado
from projeto_a.cortes import CoberturaInsuficiente, Corte, fim_do_mes
from projeto_a.db import SQL_DIR, CargaError, criar_engine, executar_sql
from projeto_a.download import ItemManifest, baixar_bases, nome_arquivo
from projeto_a.modelos import ranking
from projeto_a.qualidade import checar_codigo_compra
from projeto_a.versoes import ETAPAS, exigir_versao, versao_etapa

log = logging.getLogger(__name__)

SCHEMA = "mensal"

# A versão do código mensal usa o cálculo de AD-010 sem editar versoes.py (AD-015).
ETAPAS["mensal"] = (("download", "congelado", "mensal"), range(300, 400), "atualizar")

# Não há operação em fim de semana nem em feriado bancário: o último dia do mês pode faltar.
MAX_DIAS_SEM_OPERACAO = 4
# A fonte não tem nenhuma operação em julho de 2026 (AD-004).
LACUNAS_CONHECIDAS = frozenset({date(2026, 7, 1)})

# SQL → tabela, como em `variaveis.TABELAS`: outra população e nada da auditoria.
TABELAS_MENSAIS = {"300_populacao_mensal.sql": "populacao"} | {
    arquivo: tabela
    for arquivo, tabela in variaveis.TABELAS.items()
    if "120" <= arquivo[:3] <= "130"
}


def criar_engine_mensal() -> Engine:
    """Engine de DATABASE_URL que só enxerga `SCHEMA`."""
    url = make_url(get_database_url()).update_query_dict({"options": f"-csearch_path={SCHEMA}"})
    return criar_engine(url.render_as_string(hide_password=False))


def corte_mensal(hoje: date, m: int) -> Corte:
    """Corte no último dia do mês anterior a `hoje`, com as janelas de AD-004.

    `papel` é `teste` só porque a tabela `cortes` não tem um papel mensal: nada é avaliado.
    """
    data = fim_do_mes(hoje, -1)
    return Corte(
        data=data,
        papel="teste",
        inicio_3m=fim_do_mes(data, -3),
        inicio_6m=fim_do_mes(data, -6),
        inicio_12m=fim_do_mes(data, -12),
        inicio_vencimentos=fim_do_mes(data, -m),
        meses_historico_vencimentos=m,
        fim_alvo=fim_do_mes(data, 6),
    )


def validar_lote_mensal(raw_dir: Path, anos: tuple[int, ...]) -> list[ItemManifest]:
    """`carga.validar_lote` com outros anos de operações."""
    # `validar_lote` lê a constante do módulo, e mudar carga.py mudaria a versão (AD-015).
    original = carga.ANOS_OPERACOES
    carga.ANOS_OPERACOES = anos
    try:
        return carga.validar_lote(raw_dir)
    finally:
        carga.ANOS_OPERACOES = original


def carregar_lote(
    engine: Engine, raw_dir: Path, manifesto: Sequence[ItemManifest], pct: int
) -> None:
    """Deixa as tabelas do schema mensal só com as linhas do lote, arquivo por arquivo."""
    with engine.begin() as conn:
        executar_sql(conn, "001_schema.sql")
    for item in manifesto:
        arquivo = raw_dir / nome_arquivo(item.url)
        do_cadastro = item.dataset == DATASET_CADASTRO
        carregar = carga.carregar_investidores if do_cadastro else carga.carregar_operacoes
        carregadas = carregar(engine, arquivo, pct)[0].valor
        log.info("%s: %d linhas carregadas", arquivo.name, carregadas)
        if not do_cadastro and not carregadas:
            raise CargaError(f"{arquivo.name}: nenhuma operação válida da amostra no ano")
    with engine.begin() as conn:
        carga.reconciliar_origens(conn, manifesto)
        carga.limpar_cadastro(conn)
        conn.execute(text("ANALYZE operacoes, investidores_bruto, investidores, entidades"))


def conferir_cobertura(conn: Connection, corte: Corte) -> None:
    """Exige operações até perto do corte e em todo mês do histórico, salvo lacuna conhecida."""
    inicio = corte.inicio_vencimentos + timedelta(days=1)
    fim, vazios = executar_sql(
        conn, "032_cobertura_temporal.sql", {"inicio": inicio, "fim": corte.data}
    ).one()
    if fim is None or fim < corte.data - timedelta(days=MAX_DIAS_SEM_OPERACAO):
        raise CoberturaInsuficiente(
            f"As operações vão até {fim or 'nenhuma data'}, antes do corte mensal de {corte.data}: "
            "rode `atualizar` de novo depois que o portal publicar o mês."
        )

    def listar(meses: list[date]) -> str:
        return ", ".join(f"{mes:%Y-%m}" for mes in meses)

    if faltam := [mes for mes in vazios if mes not in LACUNAS_CONHECIDAS]:
        raise CoberturaInsuficiente(
            f"Nenhuma operação em {listar(faltam)}, dentro do histórico do corte mensal de "
            f"{corte.data}: confira a fonte."
        )
    if vazios:
        log.warning(
            "Nenhuma operação em %s, lacuna conhecida da fonte: o risco tende a sair maior",
            listar(vazios),
        )


def gravar_corte(conn: Connection, corte: Corte) -> None:
    """Deixa `corte` como a única linha da tabela `cortes` mensal."""
    executar_sql(conn, "100_cortes.sql")
    conn.execute(text("DELETE FROM cortes"))
    conn.execute(
        text(
            "INSERT INTO cortes VALUES (:data, :papel, :inicio_3m, :inicio_6m, :inicio_12m,"
            " :inicio_vencimentos, :meses_historico_vencimentos, :fim_alvo)"
        ),
        asdict(corte),
    )


def criar_procedimento(conn: Connection) -> None:
    """Cria `recalcular_variaveis()` com o texto dos arquivos SQL, para não haver outra versão.

    A trava é a de `atualizar`: quem já a tem passa, e qualquer outra sessão falha.
    """
    etapas = []
    for arquivo, tabela in TABELAS_MENSAIS.items():
        comando = (SQL_DIR / arquivo).read_text(encoding="utf-8")
        etapas.append(
            f"DROP TABLE IF EXISTS {tabela};\n"
            + comando.replace(":compra", f"'{CODIGO_COMPRA}'")
            + f"\nALTER TABLE {tabela} ADD PRIMARY KEY (corte, codigo_investidor);\n"
            f"ANALYZE {tabela};\n"
        )
    # Direto no driver: o SQLAlchemy leria como parâmetro um `:nome` do corpo.
    conn.exec_driver_sql(
        f"CREATE OR REPLACE PROCEDURE {SCHEMA}.recalcular_variaveis()\n"
        f"LANGUAGE plpgsql SET search_path = {SCHEMA} AS $corpo$\n"
        "BEGIN\n"
        "IF NOT pg_try_advisory_xact_lock(hashtext(current_schema())) THEN\n"
        "  RAISE EXCEPTION 'atualizar em curso: o recálculo não rodou';\n"
        "END IF;\n" + "\n".join(etapas) + "END\n$corpo$"
    )


def pontuar(base: pd.DataFrame, avaliado: Avaliado) -> pd.DataFrame:
    """Probabilidade e decil de risco (10 é o maior) de cada investidor, com o modelo escolhido.

    Nunca lê `alvo`, que é todo nulo no corte mensal. A ordem é a da captura: o escore sem
    calibrador, com o bucket no desempate.
    """
    variaveis.checar_colunas(variaveis.FEATURES)
    base = base.sort_values("codigo_investidor", ignore_index=True)
    X = base[list(variaveis.FEATURES)]
    modelo = avaliado.modelos[avaliado.contexto["escolhido"]]
    da_probabilidade = modelo if avaliado.calibrado is None else avaliado.calibrado
    crescente = ordenar(ranking(modelo, X), base["codigo_investidor"].map(bucket).to_numpy())[::-1]
    decil = np.empty(len(base), dtype=int)
    for i, posicoes in enumerate(np.array_split(crescente, 10), 1):
        decil[posicoes] = i
    return base[["codigo_investidor", "corte"]].assign(
        probabilidade=da_probabilidade.predict_proba(X)[:, 1], decil=decil
    )


def identidade(
    manifesto: Iterable[ItemManifest], corte: Corte, avaliado: Avaliado
) -> dict[str, Any]:
    """Tudo que define o risco publicado: os dados, o corte, a amostra, o código e o modelo."""
    return {
        "dados": sorted([item.dataset, item.id, item.sha256] for item in manifesto),
        "corte": str(corte.data),
        "amostra": avaliado.contexto["amostra"],
        "versao_mensal": versao_etapa("mensal"),
        "impressao": avaliado.impressao,
    }


def _resumir_risco(conn: Connection) -> tuple[int, str]:
    """Contagem e md5 de `risco_atual`. O texto de um float8 no PostgreSQL é exato."""
    n, soma = conn.execute(
        text(
            "SELECT count(*), md5(coalesce(string_agg(r::text, '|'"
            " ORDER BY codigo_investidor COLLATE \"C\"), '')) FROM risco_atual AS r"
        )
    ).one()
    return n, soma


def lote_vigente(conn: Connection, lote: Mapping[str, Any]) -> bool:
    """O último lote aplicado é este e `risco_atual` continua como ele a deixou."""
    if not conn.scalar(
        text(
            "SELECT to_regclass('risco_atual') IS NOT NULL"
            " AND to_regclass('ultimo_lote_aplicado') IS NOT NULL"
        )
    ):
        return False
    aplicado = conn.execute(
        text("SELECT identidade, n, soma FROM ultimo_lote_aplicado")
    ).one_or_none()
    return aplicado is not None and tuple(aplicado) == (lote, *_resumir_risco(conn))


def publicar_lote(conn: Connection, risco: pd.DataFrame, lote: Mapping[str, Any]) -> None:
    """Troca `risco_atual` e `ultimo_lote_aplicado` numa só transação."""
    executar_sql(conn, "310_risco_atual.sql")
    # DELETE, porque TRUNCATE bloquearia quem estiver lendo o lote anterior.
    conn.execute(text("DELETE FROM risco_atual"))
    colunas = ["codigo_investidor", "corte", "probabilidade", "decil"]
    with (
        conn.connection.cursor() as cursor,
        cursor.copy(f"COPY risco_atual ({', '.join(colunas)}, impressao) FROM STDIN") as copia,
    ):
        for linha in risco[colunas].itertuples(index=False):
            copia.write_row((*linha, lote["impressao"]))
    n, soma = _resumir_risco(conn)
    conn.execute(text("DELETE FROM ultimo_lote_aplicado"))
    conn.execute(
        text(
            "INSERT INTO ultimo_lote_aplicado (identidade, n, soma)"
            " VALUES (CAST(:lote AS jsonb), :n, :soma)"
        ),
        {"lote": json.dumps(lote), "n": n, "soma": soma},
    )
    conn.commit()


def atualizar(hoje: date) -> None:
    """Publica o risco do último mês fechado, ou nada se o lote já é o vigente.

    Uma falha em qualquer ponto deixa o lote anterior: a repetição refaz a carga inteira.
    """
    with criar_engine().connect() as conn:
        avaliado = carregar_avaliado(conn, config.MODELS_DIR, config.REPORTS_DIR)
    corte = corte_mensal(hoje, avaliado.contexto["meses_historico_vencimentos"])
    engine = criar_engine_mensal()
    try:
        with engine.connect() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
            conn.commit()
            # Antes do download, porque a pasta também é compartilhada. A trava é da sessão:
            # passa pelos commits e só sai quando a conexão fecha.
            if not conn.scalar(text("SELECT pg_try_advisory_lock(hashtext(current_schema()))")):
                raise CargaError("Outra execução de `atualizar` ou o recálculo está em curso.")
            conn.commit()
            _atualizar_com_trava(engine, conn, corte, avaliado)
    finally:
        # Fecha as conexões do pool: numa delas a trava continuaria presa.
        engine.dispose()


def _atualizar_com_trava(
    engine: Engine, conn: Connection, corte: Corte, avaliado: Avaliado
) -> None:
    pasta = config.RAW_DIR.parent / "mensal"
    anos = tuple(range(config.ANOS_OPERACOES[0], corte.data.year + 1))
    baixar_bases(pasta, anos)
    manifesto = validar_lote_mensal(pasta, anos)
    lote = identidade(manifesto, corte, avaliado)
    if lote_vigente(conn, lote):
        log.info("Corte %s: o lote já está aplicado, nada a gravar", corte.data)
        return
    conn.commit()

    carregar_lote(engine, pasta, manifesto, lote["amostra"]["pct"])
    checar_codigo_compra(conn)
    conferir_cobertura(conn, corte)
    gravar_corte(conn, corte)
    criar_procedimento(conn)
    conn.commit()
    conn.execute(text("CALL recalcular_variaveis()"))
    conn.commit()

    risco = pontuar(variaveis.ler_base(conn, ["teste"]), avaliado)
    exigir_versao("mensal", lote["versao_mensal"])
    publicar_lote(conn, risco, lote)
    log.info(
        "Corte %s: %d linhas gravadas em risco_atual, probabilidade média %.4f",
        corte.data,
        len(risco),
        risco["probabilidade"].mean(),
    )
