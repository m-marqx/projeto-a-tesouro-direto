"""CLI do projeto: `python -m projeto_a <comando>` (AD-003)."""

import argparse
import sys
from collections.abc import Sequence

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


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m projeto_a")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    for nome, ajuda in COMANDOS.items():
        subcomandos.add_parser(nome, help=ajuda)
    args = parser.parse_args(argv)
    print(f"{args.comando}: ainda não implementado", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
