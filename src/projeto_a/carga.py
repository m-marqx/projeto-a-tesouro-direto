"""Carga dos ZIPs no PostgreSQL."""

import json
import logging
import re
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path

from sqlalchemy import Connection, Engine, RowMapping, bindparam, text

from projeto_a import config
from projeto_a.amostra import validar_pct
from projeto_a.config import (
    ANOS_OPERACOES,
    DATASET_CADASTRO,
    DATASET_OPERACOES,
    PCT_PADRAO,
    SAL_AMOSTRA,
)
from projeto_a.db import (
    CABECALHO_INVESTIDORES,
    CABECALHO_OPERACOES,
    CargaError,
    copiar_zip,
    criar_engine,
    executar_sql,
)
from projeto_a.download import (
    MANIFEST,
    ItemManifest,
    ler_manifest,
    nome_arquivo,
    sha256_arquivo,
)
from projeto_a.qualidade import (
    LinhaRelatorio,
    checar_familias,
    conferir_carga,
    gravar_relatorio,
)
from projeto_a.versoes import exigir_versao, versao_etapa

RELATORIO = "qualidade_carga.csv"

log = logging.getLogger(__name__)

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


def _conferir_periodos(base: str, nomes: Sequence[str], esperados: Sequence[str]) -> None:
    """Exige um recurso por período. O período é o fim do nome: "até 2017" ou "de 2018"."""
    periodos = Counter(
        achado[0] if (achado := re.search(r"(até|de) \d{4}$", nome)) else nome for nome in nomes
    )
    problemas = {
        "faltam": [p for p in esperados if p not in periodos],
        "repetidos": [p for p, vezes in periodos.items() if vezes > 1],
        "inesperados": [p for p in periodos if p not in esperados],
    }
    if any(problemas.values()):
        detalhe = "; ".join(f"{tipo}: {', '.join(ps)}" for tipo, ps in problemas.items() if ps)
        raise CargaError(f"Lote de {base} incompleto ou ambíguo no manifest ({detalhe})")


def validar_lote(raw_dir: Path) -> list[ItemManifest]:
    """Confere manifest, períodos, nomes e sha256 dos ZIPs, sem tocar no banco."""
    caminho = raw_dir / MANIFEST
    refazer = "rode `python -m projeto_a baixar`"
    try:
        manifesto = ler_manifest(caminho)
    except FileNotFoundError:
        raise CargaError(f"{caminho} não existe: {refazer}") from None
    except (ValueError, TypeError) as erro:
        raise CargaError(f"{caminho} não é um manifest válido: {refazer}") from erro

    por_base: dict[str, list[str]] = {DATASET_CADASTRO: [], DATASET_OPERACOES: []}
    for item in manifesto:
        if item.dataset not in por_base:
            raise CargaError(f"{caminho}: dataset desconhecido em {item.nome!r}")
        por_base[item.dataset].append(item.nome)
    # O cadastro vai até o último ano listado, que não pode ser anterior ao das operações.
    anos = [int(n[-4:]) for n in por_base[DATASET_CADASTRO] if re.search(r"de \d{4}$", n)]
    ultimo_ano = max([*anos, *ANOS_OPERACOES])
    _conferir_periodos(
        "cadastro",
        por_base[DATASET_CADASTRO],
        ["até 2017", *(f"de {ano}" for ano in range(2018, ultimo_ano + 1))],
    )
    _conferir_periodos(
        "operações", por_base[DATASET_OPERACOES], [f"de {ano}" for ano in ANOS_OPERACOES]
    )

    # casefold: no Windows, nomes que só diferem em maiúsculas são o mesmo arquivo.
    vezes = Counter(nome_arquivo(item.url).casefold() for item in manifesto)
    if repetidos := sorted(nome for nome, n in vezes.items() if n > 1):
        raise CargaError(f"Mais de um recurso no manifest usa o arquivo {', '.join(repetidos)}")
    for item in manifesto:
        arquivo = raw_dir / nome_arquivo(item.url)
        if not arquivo.is_file():
            raise CargaError(f"{arquivo} está no manifest e não existe: {refazer}")
        if sha256_arquivo(arquivo) != item.sha256:
            raise CargaError(f"{arquivo}: sha256 diferente do manifest: {refazer}")
    return manifesto


def reconciliar_origens(conn: Connection, manifesto: Sequence[ItemManifest]) -> None:
    """Apaga de cada base as linhas de arquivos que não são dela no manifesto atual.

    Consulta o que está no banco, então também remove sobras de cargas interrompidas.
    """
    for tabela, dataset in (
        ("investidores_bruto", DATASET_CADASTRO),
        ("operacoes", DATASET_OPERACOES),
    ):
        atuais = [nome_arquivo(item.url) for item in manifesto if item.dataset == dataset]
        apagadas = conn.execute(
            text(f"DELETE FROM {tabela} WHERE arquivo_origem NOT IN :atuais").bindparams(
                bindparam("atuais", expanding=True)
            ),
            {"atuais": atuais},
        ).rowcount
        if apagadas:
            log.info("%s: %d linhas de origens fora do manifesto apagadas", tabela, apagadas)


def carregar(pct: int = PCT_PADRAO) -> Path:
    """Carrega o lote do manifest e devolve o caminho do relatório de qualidade.

    Até a validação do lote, nada muda no banco. Depois dela, os metadados `carga` e `base` são
    apagados e `carga` só volta a existir se tudo der certo.
    """
    inicio = time.perf_counter()
    try:
        validar_pct(pct)
    except ValueError as erro:
        raise CargaError(str(erro)) from erro
    versao = versao_etapa("carga")
    engine = criar_engine()
    manifesto = validar_lote(config.RAW_DIR)

    with engine.begin() as conn:
        executar_sql(conn, "001_schema.sql")
        conn.execute(text("DELETE FROM metadados_pipeline WHERE etapa IN ('carga', 'base')"))

    linhas: list[LinhaRelatorio] = []
    for item in manifesto:
        arquivo = config.RAW_DIR / nome_arquivo(item.url)
        log.info("%s: carregando", arquivo.name)
        carregar_arquivo = (
            carregar_investidores if item.dataset == DATASET_CADASTRO else carregar_operacoes
        )
        do_arquivo = carregar_arquivo(engine, arquivo, pct)
        carregadas = do_arquivo[0].valor
        log.info("%s: %d linhas carregadas", arquivo.name, carregadas)
        if item.dataset == DATASET_OPERACOES and not carregadas:
            # A cobertura publicada supõe todos os anos carregados (AD-004).
            raise CargaError(f"{arquivo.name}: nenhuma operação válida da amostra no ano")
        linhas += do_arquivo

    with engine.begin() as conn:
        reconciliar_origens(conn, manifesto)
        linhas += limpar_cadastro(conn)
        conn.execute(text("ANALYZE operacoes, investidores_bruto, investidores, entidades"))

    # Fora da transação acima: se uma checagem falha, os dados ficam para diagnóstico.
    with engine.begin() as conn:
        checagens, fim_cobertura = conferir_carga(conn, pct)
        exigir_versao("carga", versao)
        relatorio = config.REPORTS_DIR / RELATORIO
        gravar_relatorio([*checagens, *linhas], relatorio)
        conteudo = {
            "manifesto": [asdict(item) for item in manifesto],
            "pct": pct,
            "sal": SAL_AMOSTRA,
            "inicio_cobertura": str(date(min(ANOS_OPERACOES), 1, 1)),
            "fim_cobertura": str(fim_cobertura),
            "versao_carga": versao,
        }
        conn.execute(
            text("INSERT INTO metadados_pipeline VALUES ('carga', CAST(:conteudo AS jsonb))"),
            {"conteudo": json.dumps(conteudo, ensure_ascii=False)},
        )
    log.info("Carga concluída; duração: %.0f s", time.perf_counter() - inicio)
    return relatorio
