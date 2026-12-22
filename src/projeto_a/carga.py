"""Carga dos ZIPs no PostgreSQL."""

from pathlib import Path

from sqlalchemy import Engine, text

from projeto_a.db import CABECALHO_OPERACOES, copiar_zip, executar_sql
from projeto_a.qualidade import LinhaRelatorio, checar_familias

COLUNAS_CONVERTIDAS = (
    "data_operacao",
    "vencimento",
    "quantidade",
    "valor_titulo",
    "valor_operacao",
)
COLUNAS_DE_DOMINIO = ("tipo_operacao", "canal")


def carregar_operacoes(engine: Engine, caminho_zip: Path, pct: int) -> list[LinhaRelatorio]:
    """Substitui as operações de um arquivo numa transação; qualquer falha preserva as antigas."""
    arquivo = caminho_zip.name
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE stg_operacoes"))
        copiar_zip(conn.connection, caminho_zip, "stg_operacoes", CABECALHO_OPERACOES)
        familias = checar_familias(conn, arquivo, pct)
        conn.execute(text("DELETE FROM operacoes WHERE arquivo_origem = :a"), {"a": arquivo})
        contagens = (
            executar_sql(conn, "010_tipar_operacoes.sql", {"arquivo": arquivo, "pct": pct})
            .mappings()
            .one()
        )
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
