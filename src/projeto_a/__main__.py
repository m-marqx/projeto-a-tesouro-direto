"""CLI do projeto: `python -m projeto_a <comando>` (AD-003)."""

import argparse
import logging
import sys
from collections.abc import Sequence

import psycopg
from sqlalchemy.exc import DBAPIError

from projeto_a import config
from projeto_a.avaliacao_teste import DivergenciaReproducao, TesteJaAvaliado, rodar_avaliacao
from projeto_a.carga import carregar
from projeto_a.config import PCT_PADRAO, ConfigError
from projeto_a.cortes import CoberturaInsuficiente
from projeto_a.db import CargaError, criar_engine
from projeto_a.download import DownloadError, PortalError, baixar_bases
from projeto_a.figuras import gerar_todas
from projeto_a.hipoteses import rodar
from projeto_a.qualidade import ChecagemFalhou
from projeto_a.treino import rodar_treino
from projeto_a.variaveis import LeakageError, construir, gravar_populacao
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
}
ERROS_CONHECIDOS = (
    CargaError,
    ChecagemFalhou,
    CoberturaInsuficiente,
    ConfigError,
    DivergenciaReproducao,
    DownloadError,
    LeakageError,
    PortalError,
    TesteJaAvaliado,
    VersaoError,
    OSError,
    DBAPIError,
    psycopg.Error,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m projeto_a")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    parsers = {nome: subcomandos.add_parser(nome, help=ajuda) for nome, ajuda in COMANDOS.items()}
    parsers["carregar"].add_argument(
        "--pct", type=int, default=PCT_PADRAO, help="percentual da amostra, de 1 a 100"
    )
    parsers["avaliar-teste"].add_argument(
        "--nova-avaliacao",
        action="store_true",
        help="acrescenta outra avaliação ao registro do teste, a citar no README",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        if args.comando == "baixar":
            print(baixar_bases(config.RAW_DIR))
        elif args.comando == "carregar":
            print(carregar(args.pct))
        elif args.comando == "variaveis":
            relatorio = config.REPORTS_DIR / "populacao_cortes.csv"
            with criar_engine().connect() as conn:
                construir(conn)
                gravar_populacao(conn, relatorio)
            print(relatorio)
        elif args.comando == "hipoteses":
            with criar_engine().connect() as conn:
                print(*rodar(conn, config.REPORTS_DIR), sep="\n")
        elif args.comando == "treinar":
            with criar_engine().connect() as conn:
                print(*rodar_treino(conn, config.MODELS_DIR, config.REPORTS_DIR), sep="\n")
        elif args.comando == "avaliar-teste":
            with criar_engine().connect() as conn:
                caminhos = rodar_avaliacao(
                    conn, config.MODELS_DIR, config.REPORTS_DIR, args.nova_avaliacao
                )
            print(*caminhos, sep="\n")
        elif args.comando == "figuras":
            print(*gerar_todas(config.REPORTS_DIR), sep="\n")
        else:
            print(f"{args.comando}: ainda não implementado", file=sys.stderr)
            return 2
    except ERROS_CONHECIDOS as erro:
        # Só a primeira linha: o DETAIL do PostgreSQL pode trazer dados do investidor (AD-008).
        print(f"Erro: {str(erro).splitlines()[0]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
