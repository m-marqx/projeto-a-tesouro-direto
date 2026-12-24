"""Publicação das saídas de `all` como um conjunto: ou entra tudo, ou fica o que havia antes.

Tudo acontece na pasta `.all` de cada destino, no mesmo volume dele: `novo` recebe as saídas da
execução e `anterior` guarda os arquivos substituídos. A lista das trocas é gravada em disco antes
da primeira, então a execução seguinte consegue desfazer uma promoção interrompida. O registro do
teste nunca é copiado, restaurado ou removido aqui: só `concluir_registro` o completa (AVA-01).
"""

import json
import logging
import shutil
from pathlib import Path

from projeto_a.avaliacao_teste import (
    METRICAS_TESTE,
    REGISTRO,
    concluir_registro,
    gravar_registro,
    ler_registro,
)

PASTA = ".all"
LISTA = "promocao.json"

log = logging.getLogger(__name__)


class PublicacaoError(Exception):
    """Uma promoção interrompida não pôde ser desfeita."""


def preparar(*destinos: Path) -> list[Path]:
    """Pastas vazias, uma por destino, para as saídas da execução. Não conhece outra em curso."""
    novas = []
    for destino in destinos:
        if (destino / PASTA).exists():
            shutil.rmtree(destino / PASTA)
        novas.append(destino / PASTA / "novo")
        novas[-1].mkdir(parents=True)
    return novas


def limpar(*destinos: Path) -> None:
    """Apaga as pastas da execução, menos se ainda há uma promoção a desfazer."""
    if not any((destino / PASTA / LISTA).exists() for destino in destinos):
        for destino in destinos:
            shutil.rmtree(destino / PASTA, ignore_errors=True)


def _entrada_concluida(registro: Path, impressao: str) -> bool:
    ultima = ler_registro(registro)[-1:]
    return bool(ultima and ultima[0]["impressao"] == impressao and ultima[0]["sha256_metricas"])


def recuperar(reports_dir: Path) -> None:
    """Termina uma promoção interrompida. Pode ser repetida se ela mesma for interrompida.

    A promoção valeu se concluiu a entrada do registro que estava pendente. Sem entrada pendente,
    ela só vale quando a lista some; se a lista ainda existe, os arquivos anteriores voltam.
    """
    lista = reports_dir / PASTA / LISTA
    if not lista.exists():
        return
    try:
        # gravar_registro só grava listas: esta tem um item.
        [promocao] = json.loads(lista.read_text(encoding="utf-8"))
        pendente, impressao = promocao["pendente"], promocao["impressao"]
        trocas = [(Path(t["destino"]), Path(t["copia"]), t["existia"]) for t in promocao["trocas"]]
    except (ValueError, KeyError, TypeError):
        raise PublicacaoError(
            f"{lista} está ilegível e descreve uma publicação interrompida: os arquivos "
            f"anteriores estão nas pastas {PASTA}/anterior; reponha-os e apague a lista."
        ) from None
    if not (pendente and _entrada_concluida(reports_dir / REGISTRO, impressao)):
        for destino, copia, existia in trocas:
            if not existia:
                destino.unlink(missing_ok=True)
            elif copia.exists():
                copia.replace(destino)
        log.warning("Publicação interrompida: os arquivos anteriores foram restaurados")
    lista.unlink()


def publicar(reports_dir: Path, models_dir: Path, impressao: str) -> list[Path]:
    """Promove os arquivos de `novo` e, por último, conclui a entrada pendente do registro."""
    registro = reports_dir / REGISTRO
    lista = reports_dir / PASTA / LISTA
    pendente = not _entrada_concluida(registro, impressao)
    trocas = []
    for raiz in (reports_dir, models_dir):
        novo = raiz / PASTA / "novo"
        for origem in sorted(novo.rglob("*")):
            nome = origem.relative_to(novo)
            if origem.is_file() and origem.name != REGISTRO:
                copia = raiz / PASTA / "anterior" / nome
                trocas.append((origem, raiz / nome, copia, (raiz / nome).exists()))
    promocao = {
        "impressao": impressao,
        "pendente": pendente,
        "trocas": [
            {"destino": str(destino.resolve()), "copia": str(copia.resolve()), "existia": existia}
            for _, destino, copia, existia in trocas
        ],
    }
    gravar_registro(lista, [promocao])
    try:
        for origem, destino, copia, existia in trocas:
            if existia:
                # Mover, e não copiar: o conteúdo anterior nunca é regravado.
                copia.parent.mkdir(parents=True, exist_ok=True)
                destino.replace(copia)
            destino.parent.mkdir(parents=True, exist_ok=True)
            origem.replace(destino)
        if pendente:
            concluir_registro(registro, impressao, reports_dir / METRICAS_TESTE)
        lista.unlink()
    except BaseException:
        recuperar(reports_dir)
        raise
    return [destino for _, destino, _, _ in trocas]
