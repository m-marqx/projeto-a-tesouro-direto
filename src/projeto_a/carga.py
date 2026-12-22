"""Carga dos ZIPs no PostgreSQL."""

from pathlib import Path

from sqlalchemy import Connection, Engine, RowMapping, text

from projeto_a.db import (
    CABECALHO_INVESTIDORES,
    CABECALHO_OPERACOES,
    copiar_zip,
    executar_sql,
)
from projeto_a.qualidade import LinhaRelatorio, checar_familias

COLUNAS_CONVERTIDAS = (
    "data_operacao",
    "vencimento",
    "quantidade",
    "valor_titulo",
    "valor_operacao",
)
COLUNAS_DE_DOMINIO = ("tipo_operacao", "canal")


def _tipar(conn: Connection, tabela: str, sql: str, arquivo: str, pct: int) -> RowMapping:
    """Troca as linhas de `arquivo` em `tabela` pelas da staging e devolve as contagens."""
    conn.execute(text(f"DELETE FROM {tabela} WHERE arquivo_origem = :a"), {"a": arquivo})
    return executar_sql(conn, sql, {"arquivo": arquivo, "pct": pct}).mappings().one()


def carregar_operacoes(engine: Engine, caminho_zip: Path, pct: int) -> list[LinhaRelatorio]:
    """Substitui as operações de um arquivo numa transação; qualquer falha preserva as antigas."""
    arquivo = caminho_zip.name
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE stg_operacoes"))
        copiar_zip(conn.connection, caminho_zip, "stg_operacoes", CABECALHO_OPERACOES)
        familias = checar_familias(conn, arquivo, pct)
        contagens = _tipar(conn, "operacoes", "010_tipar_operacoes.sql", arquivo, pct)
        # Cada CSV tem cerca de 1 GB: não deixar a staging ocupando disco entre os arquivos.
        conn.execute(text("TRUNCATE stg_operacoes"))
    return [
        LinhaRelatorio("linhas_carregadas", arquivo, contagens["carregadas"]),
        *(
            LinhaRelatorio("linhas_invalidas", f"{arquivo}/{coluna}", contagens[coluna])
            for coluna in COLUNAS_CONVERTIDAS
        ),
        *(
            LinhaRelatorio("fora_do_dominio", f"{arquivo}/{coluna}", contagens[coluna])
            for coluna in COLUNAS_DE_DOMINIO
        ),
        LinhaRelatorio("valor_nao_positivo", arquivo, contagens["valor_nao_positivo"]),
        familias,
    ]


def carregar_investidores(engine: Engine, caminho_zip: Path, pct: int) -> list[LinhaRelatorio]:
    """Substitui as linhas do cadastro de um arquivo, nas mesmas condições das operações."""
    arquivo = caminho_zip.name
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE stg_investidores"))
        copiar_zip(conn.connection, caminho_zip, "stg_investidores", CABECALHO_INVESTIDORES)
        contagens = _tipar(conn, "investidores_bruto", "011_tipar_investidores.sql", arquivo, pct)
        conn.execute(text("TRUNCATE stg_investidores"))
    return [
        LinhaRelatorio("linhas_carregadas", arquivo, contagens["carregadas"]),
        *(
            LinhaRelatorio("linhas_invalidas", f"{arquivo}/{coluna}", contagens[coluna])
            for coluna in ("data_adesao", "idade")
        ),
        LinhaRelatorio("idade_00", arquivo, contagens["idade_00"]),
    ]


def limpar_cadastro(conn: Connection) -> list[LinhaRelatorio]:
    """Recria `investidores` e `entidades` e devolve as contagens de códigos e duplicatas."""
    executar_sql(conn, "020_limpar_cadastro.sql")
    contagens = executar_sql(conn, "034_cadastro.sql").mappings().one()
    return [
        LinhaRelatorio("codigos_amostrados", "operacoes", contagens["codigos_operacoes"]),
        LinhaRelatorio("codigos_amostrados", "cadastro", contagens["codigos_cadastro"]),
        LinhaRelatorio("duplicatas_removidas", "cadastro", contagens["duplicatas_removidas"]),
        *(
            LinhaRelatorio("codigos_por_classe", classe, contagens[classe])
            for classe in ("pf", "pj", "caridade")
        ),
    ]
