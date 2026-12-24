"""CLI do projeto: `python -m projeto_a <comando>` (AD-003)."""

import argparse
import json
import logging
import sys
import time
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import psycopg
from sqlalchemy.exc import DBAPIError

from projeto_a import config
from projeto_a.avaliacao_teste import (
    REGISTRO,
    DivergenciaReproducao,
    TesteJaAvaliado,
    rodar_avaliacao,
)
from projeto_a.carga import carregar
from projeto_a.config import PCT_PADRAO, ConfigError
from projeto_a.cortes import CoberturaInsuficiente
from projeto_a.db import CargaError, criar_engine
from projeto_a.download import (
    DownloadError,
    ItemManifest,
    PortalError,
    baixar_bases,
    gravar_manifest,
)
from projeto_a.figuras import gerar_todas
from projeto_a.hipoteses import rodar
from projeto_a.mensal import atualizar
from projeto_a.publicacao import PublicacaoError, limpar, preparar, publicar, recuperar
from projeto_a.qualidade import ChecagemFalhou
from projeto_a.sensibilidade import rodar_sensibilidade
from projeto_a.treino import MANIFEST_MODELOS, rodar_treino
from projeto_a.variaveis import (
    LeakageError,
    construir,
    exigir_base_atual,
    gravar_csv,
    gravar_populacao,
)
from projeto_a.versoes import VersaoError

COMANDOS = {
    "baixar": "baixa os ZIPs do Tesouro Transparente",
    "carregar": "carrega a amostra no PostgreSQL",
    "variaveis": "constrói população, alvo e variáveis",
    "hipoteses": "roda o teste de hipótese e o Kaplan-Meier",
    "treinar": "treina e compara os modelos na validação",
    "avaliar-teste": "avalia uma vez no corte de teste",
    "figuras": "gera as figuras",
    "all": "roda o pipeline inteiro",
    "sensibilidade": "refaz a validação com alvos de 3, 6 e 12 meses",
    "atualizar": "publica no banco o risco do último mês fechado",
}
ETAPAS = (
    "baixar",
    "carregar",
    "variaveis",
    "hipoteses",
    "treinar",
    "avaliar-teste",
    "figuras",
)
ERROS_CONHECIDOS = (
    CargaError,
    ChecagemFalhou,
    CoberturaInsuficiente,
    ConfigError,
    DivergenciaReproducao,
    DownloadError,
    LeakageError,
    PortalError,
    PublicacaoError,
    TesteJaAvaliado,
    VersaoError,
    OSError,
    DBAPIError,
    psycopg.Error,
)

log = logging.getLogger(__name__)


def rodar_etapa(
    etapa: str,
    reports_dir: Path,
    models_dir: Path,
    pct: int = PCT_PADRAO,
    nova_avaliacao: bool = False,
    registro: Path | None = None,
) -> list[Path]:
    """Roda uma etapa com as saídas nas pastas dadas.

    `registro` é o registro persistente do teste, fora de `reports_dir`; a entrada dele fica
    incompleta até a publicação.
    """
    if etapa == "baixar":
        return [baixar_bases(config.RAW_DIR)]
    if etapa == "carregar":
        # `carregar` grava em config.REPORTS_DIR, e mudar carga.py mudaria a versão (AD-010).
        original = config.REPORTS_DIR
        config.REPORTS_DIR = reports_dir
        try:
            return [carregar(pct)]
        finally:
            config.REPORTS_DIR = original
    if etapa == "figuras":
        return gerar_todas(reports_dir)
    if etapa == "atualizar":
        atualizar(date.today())
        return []
    with criar_engine().connect() as conn:
        if etapa == "variaveis":
            relatorio = reports_dir / "populacao_cortes.csv"
            construir(conn)
            gravar_populacao(conn, relatorio)
            return [relatorio]
        if etapa == "hipoteses":
            return rodar(conn, reports_dir)
        if etapa == "treinar":
            return rodar_treino(conn, models_dir, reports_dir)
        if etapa == "sensibilidade":
            return rodar_sensibilidade(conn, models_dir, reports_dir)
        return rodar_avaliacao(
            conn,
            models_dir,
            reports_dir,
            nova_avaliacao,
            registro_path=registro,
            adiar_conclusao=registro is not None,
        )


def rodar_tudo(sem_download: bool, nova_avaliacao: bool) -> list[Path]:
    """Roda as sete etapas em pastas próprias e só publica o conjunto se todas derem certo."""
    destinos = (config.REPORTS_DIR, config.MODELS_DIR)
    registro = config.REPORTS_DIR / REGISTRO
    reports, models = preparar(*destinos)
    try:
        tempos = []
        for etapa in ETAPAS:
            log.info("Etapa %s", etapa)
            inicio, relogio = datetime.now(UTC), time.perf_counter()
            if not (sem_download and etapa == "baixar"):
                rodar_etapa(
                    etapa, reports, models, nova_avaliacao=nova_avaliacao, registro=registro
                )
            tempos.append(
                {
                    "etapa": etapa,
                    "segundos": round(time.perf_counter() - relogio, 1),
                    "inicio": inicio.isoformat(timespec="seconds"),
                    "pct": PCT_PADRAO,
                }
            )
        tempos.append(
            tempos[1]
            | {
                "etapa": "total_sem_download",
                "segundos": round(sum(t["segundos"] for t in tempos[1:]), 1),
            }
        )
        gravar_csv(reports / "tempos.csv", list(tempos[0]), tempos)
        # O da carga no banco: o manifesto bruto pode ter mudado desde então.
        with criar_engine().connect() as conn:
            itens = exigir_base_atual(conn)["carga"]["manifesto"]
        gravar_manifest([ItemManifest(**item) for item in itens], reports / "manifest_dados.json")
        modelos = json.loads((models / MANIFEST_MODELOS).read_text(encoding="utf-8"))
        return publicar(*destinos, modelos["impressao"])
    finally:
        limpar(*destinos)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m projeto_a")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    parsers = {nome: subcomandos.add_parser(nome, help=ajuda) for nome, ajuda in COMANDOS.items()}
    parsers["carregar"].add_argument(
        "--pct", type=int, default=PCT_PADRAO, help="percentual da amostra, de 1 a 100"
    )
    for comando in ("avaliar-teste", "all"):
        parsers[comando].add_argument(
            "--nova-avaliacao",
            action="store_true",
            help="acrescenta outra avaliação ao registro do teste, a citar no README",
        )
    parsers["all"].add_argument(
        "--sem-download",
        action="store_true",
        help="usa os ZIPs e o manifest.json que já estão na pasta de dados brutos",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        recuperar(config.REPORTS_DIR)
        if args.comando == "all":
            caminhos = rodar_tudo(args.sem_download, args.nova_avaliacao)
        else:
            caminhos = rodar_etapa(
                args.comando,
                config.REPORTS_DIR,
                config.MODELS_DIR,
                getattr(args, "pct", PCT_PADRAO),
                getattr(args, "nova_avaliacao", False),
            )
        print(*caminhos, sep="\n")
    except ERROS_CONHECIDOS as erro:
        # Só a primeira linha: o DETAIL do PostgreSQL pode trazer dados do investidor (AD-008).
        print(f"Erro: {str(erro).splitlines()[0]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
