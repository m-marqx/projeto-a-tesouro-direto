"""Download dos ZIPs do Tesouro Transparente, com manifest das versões baixadas."""

import hashlib
import json
import logging
import shutil
import urllib.request
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from projeto_a.config import ANOS_OPERACOES, DATASET_CADASTRO, DATASET_OPERACOES, RAW_DIR

API_URL = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show"
MANIFEST = "manifest.json"
TIMEOUT_S = 60
BLOCO = 1024 * 1024

log = logging.getLogger(__name__)


class PortalError(Exception):
    """A API do portal não respondeu ou devolveu erro."""

    def __init__(self, url: str, status: int | None, motivo: str = "") -> None:
        super().__init__(f"Falha na API do portal: {url} (status HTTP {status}) {motivo}".rstrip())
        self.url = url
        self.status = status


class DownloadError(Exception):
    """Um recurso não pôde ser baixado por inteiro."""


@dataclass(frozen=True)
class Recurso:
    id: str
    nome: str
    formato: str
    url: str
    size: int
    last_modified: str | None


@dataclass(frozen=True)
class ItemManifest:
    dataset: str
    id: str
    nome: str
    url: str
    size: int
    last_modified: str | None
    sha256: str


def nome_arquivo(url: str) -> str:
    """Nome do ZIP em disco. O nome do recurso não serve: ZIP e CSV têm o mesmo."""
    return Path(urlsplit(url).path).name


def sha256_arquivo(caminho: Path) -> str:
    with caminho.open("rb") as arquivo:
        return hashlib.file_digest(arquivo, "sha256").hexdigest()


def listar_recursos(dataset_id: str) -> list[Recurso]:
    url = f"{API_URL}?id={dataset_id}"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as resposta:
            status = resposta.status
            corpo = resposta.read()
    except (OSError, HTTPException) as erro:
        raise PortalError(url, getattr(erro, "code", None), str(erro)) from erro
    try:
        dados = json.loads(corpo)
    except ValueError as erro:
        raise PortalError(url, status, "resposta não é JSON") from erro
    if dados.get("success") is not True:
        raise PortalError(url, status, "success = false")
    return [
        Recurso(
            id=r["id"],
            nome=r["name"],
            formato=r["format"],
            url=r["url"],
            size=int(r["size"] or 0),
            last_modified=r["last_modified"],
        )
        for r in dados["result"]["resources"]
    ]


def selecionar(
    recursos: Iterable[Recurso], base: Literal["cadastro", "operacoes"]
) -> list[Recurso]:
    anos = tuple(str(ano) for ano in ANOS_OPERACOES)
    return [
        r
        for r in recursos
        if r.formato.upper() == "ZIP" and (base == "cadastro" or r.nome.endswith(anos))
    ]


def _pode_reutilizar(recurso: Recurso, destino: Path, anterior: ItemManifest | None) -> bool:
    return (
        anterior is not None
        and bool(recurso.last_modified)
        and (recurso.id, recurso.url, recurso.size, recurso.last_modified)
        == (anterior.id, anterior.url, anterior.size, anterior.last_modified)
        and destino.is_file()
        and destino.stat().st_size == anterior.size
        and sha256_arquivo(destino) == anterior.sha256
    )


def baixar(
    recurso: Recurso, destino: Path, anterior: ItemManifest | None = None, tentativas: int = 3
) -> Path:
    """Baixa o recurso inteiro: o portal ignora `Range`, então não há retomada."""
    if _pode_reutilizar(recurso, destino, anterior):
        log.info("%s: reutilizado", destino.name)
        return destino
    parcial = destino.with_name(destino.name + ".part")
    motivo = ""
    for tentativa in range(1, tentativas + 1):
        try:
            with (
                urllib.request.urlopen(recurso.url, timeout=TIMEOUT_S) as resposta,
                parcial.open("wb") as saida,
            ):
                shutil.copyfileobj(resposta, saida, BLOCO)
            tamanho = parcial.stat().st_size
            if tamanho == recurso.size:
                parcial.replace(destino)
                log.info("%s: baixado, %d bytes", destino.name, tamanho)
                return destino
            motivo = f"{tamanho} bytes em vez de {recurso.size}"
        except (OSError, HTTPException) as erro:
            motivo = str(erro)
        finally:
            parcial.unlink(missing_ok=True)
        log.warning("%s: tentativa %d falhou: %s", destino.name, tentativa, motivo)
    raise DownloadError(
        f"Falha ao baixar {recurso.nome!r} depois de {tentativas} tentativas: {motivo}"
    )


def ler_manifest(caminho: Path) -> list[ItemManifest]:
    return [ItemManifest(**item) for item in json.loads(caminho.read_text(encoding="utf-8"))]


def gravar_manifest(itens: Iterable[ItemManifest], caminho: Path) -> None:
    ordenados = sorted(itens, key=lambda item: (item.nome, item.id))
    parcial = caminho.with_name(caminho.name + ".part")
    try:
        parcial.write_text(
            json.dumps([asdict(i) for i in ordenados], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        parcial.replace(caminho)
    finally:
        parcial.unlink(missing_ok=True)


def baixar_bases(raw_dir: Path = RAW_DIR) -> Path:
    """Baixa as duas bases e só então substitui o manifest. Devolve o caminho dele."""
    recursos = [
        (dataset, recurso)
        for dataset, base in ((DATASET_CADASTRO, "cadastro"), (DATASET_OPERACOES, "operacoes"))
        for recurso in selecionar(listar_recursos(dataset), base)
    ]
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest = raw_dir / MANIFEST
    anteriores = {i.id: i for i in ler_manifest(manifest)} if manifest.is_file() else {}
    itens = []
    for dataset, r in recursos:
        caminho = baixar(r, raw_dir / nome_arquivo(r.url), anteriores.get(r.id))
        itens.append(
            ItemManifest(
                dataset, r.id, r.nome, r.url, r.size, r.last_modified, sha256_arquivo(caminho)
            )
        )
    gravar_manifest(itens, manifest)
    return manifest
