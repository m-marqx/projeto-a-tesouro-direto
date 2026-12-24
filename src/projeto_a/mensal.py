"""Risco do último mês fechado, num schema próprio (comando `atualizar`).

A carga, as variáveis e o modelo são os do experimento, importados sem mudança (AD-015). O
`search_path` separa as tabelas: os nomes são os mesmos nos dois schemas.
"""

from dataclasses import asdict
from datetime import date

from sqlalchemy import Connection, Engine, make_url, text

from projeto_a.config import CODIGO_COMPRA, get_database_url
from projeto_a.cortes import Corte, fim_do_mes
from projeto_a.db import SQL_DIR, criar_engine, executar_sql
from projeto_a.variaveis import TABELAS

SCHEMA = "mensal"

# SQL → tabela, como em `variaveis.TABELAS`: outra população e nada da auditoria.
TABELAS_MENSAIS = {"300_populacao_mensal.sql": "populacao"} | {
    arquivo: tabela for arquivo, tabela in TABELAS.items() if "120" <= arquivo[:3] <= "130"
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
