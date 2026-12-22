"""Identidade do código que produziu os dados de cada etapa (AD-010)."""

import hashlib
import json

from projeto_a.config import RAIZ

# Etapa → módulos, faixa de prefixos de sql/ e comando que refaz a etapa.
ETAPAS = {
    "carga": (("config", "amostra", "db", "carga", "qualidade"), range(0, 100), "carregar"),
    "base": (("cortes", "variaveis"), range(100, 141), "variaveis"),
    "modelagem": (("modelos", "avaliacao", "treino", "avaliacao_teste"), range(0), "treinar"),
}
COMUNS = (".python-version", "uv.lock")
MODULOS_COMUNS = ("versoes", "privacidade")


class VersaoError(Exception):
    """Os dados não foram produzidos pelo código atual."""


def versao_etapa(etapa: str) -> str:
    """sha256 dos arquivos de cálculo da etapa, igual em qualquer sistema (UTF-8 e LF)."""
    modulos, prefixos, _ = ETAPAS[etapa]
    caminhos = [
        *COMUNS,
        *(f"src/projeto_a/{modulo}.py" for modulo in (*modulos, *MODULOS_COMUNS)),
        *(
            f"sql/{arquivo.name}"
            for arquivo in (RAIZ / "sql").glob("[0-9][0-9][0-9]_*.sql")
            if int(arquivo.name[:3]) in prefixos
        ),
    ]
    pares = [
        (caminho, hashlib.sha256(_normalizado(caminho)).hexdigest()) for caminho in sorted(caminhos)
    ]
    return hashlib.sha256(json.dumps(pares, separators=(",", ":")).encode()).hexdigest()


def _normalizado(caminho: str) -> bytes:
    conteudo = (RAIZ / caminho).read_bytes().decode("utf-8")
    return conteudo.replace("\r\n", "\n").encode("utf-8")


def exigir_versao(etapa: str, registrada: str | None) -> None:
    """Levanta `VersaoError` se `registrada` falta ou não é a versão do código atual."""
    if registrada != versao_etapa(etapa):
        raise VersaoError(
            f"Os dados da etapa {etapa!r} não são do código atual: "
            f"rode `python -m projeto_a {ETAPAS[etapa][2]}` de novo."
        )
