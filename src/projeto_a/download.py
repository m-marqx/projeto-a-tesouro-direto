"""Download dos ZIPs do Tesouro Transparente, com manifest das versões baixadas."""

import hashlib
import json
import logging
import time
import urllib.request
import zlib
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

from projeto_a.config import ANOS_OPERACOES, DATASET_CADASTRO, DATASET_OPERACOES, RAW_DIR

API_URL = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show"
MANIFEST = "manifest.json"
TIMEOUT_S = 60
PAUSA_S = 5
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
            formato=r["format"] or "",
            url=r["url"],
            size=int(r["size"] or 0),
            last_modified=r["last_modified"],
        )
        for r in dados["result"]["resources"]
    ]


def selecionar(
    recursos: Iterable[Recurso],
    base: Literal["cadastro", "operacoes"],
    anos: Iterable[int] = ANOS_OPERACOES,
) -> list[Recurso]:
    """ZIPs da base; `anos` filtra só as operações."""
    finais = tuple(str(ano) for ano in anos)
    return [
        r
        for r in recursos
        if r.formato.upper() == "ZIP" and (base == "cadastro" or r.nome.endswith(finais))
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


def _zip_integro(caminho: Path) -> bool:
    try:
        with ZipFile(caminho) as pacote:
            return pacote.testzip() is None
    except (BadZipFile, zlib.error, EOFError, RuntimeError, UnicodeDecodeError):
        # As duas últimas vêm de cabeçalho danificado: método, senha ou nome inválidos.
        return False


def baixar(
    recurso: Recurso, destino: Path, anterior: ItemManifest | None = None, tentativas: int = 3
) -> Path:
    """Baixa o recurso, retomando de onde parou: o portal corta transferências de 2 minutos.

    Desiste depois de `tentativas` seguidas sem avançar, ou de `tentativas` recomeços do zero no
    total. O arquivo anterior só é substituído por um ZIP com o tamanho da API e CRC correto.
    """
    if _pode_reutilizar(recurso, destino, anterior):
        log.info("%s: reutilizado", destino.name)
        return destino
    parcial = destino.with_name(destino.name + ".part")
    parcial.unlink(missing_ok=True)  # sobra de execução interrompida: versão desconhecida
    etag: str | None = None  # versão remota dos bytes em `parcial`; sem ela, recomeça do zero
    tamanho = falhas = recomecos = 0
    try:
        while True:
            antes = tamanho
            recomecou = False
            try:
                cabecalhos = {"Range": f"bytes={antes}-", "If-Range": etag} if etag else {}
                pedido = urllib.request.Request(recurso.url, headers=cabecalhos)
                with urllib.request.urlopen(pedido, timeout=TIMEOUT_S) as resposta:
                    continua = bool(etag) and antes > 0 and resposta.status == 206
                    recomecou = antes > 0 and not continua
                    posicao = resposta.headers["Content-Range"] or ""
                    mesma_versao = resposta.headers["ETag"] == etag
                    etag = resposta.headers["ETag"]
                    if continua and not (mesma_versao and posicao.startswith(f"bytes {antes}-")):
                        etag = None
                        raise OSError("retomada com outra versão ou posição; recomeçando do zero")
                    with parcial.open("ab" if continua else "wb") as saida:
                        # read1 entrega o que chegou antes de um corte; read descartaria o bloco.
                        while bloco := resposta.read1(BLOCO):
                            saida.write(bloco)
                tamanho = parcial.stat().st_size
                if tamanho == recurso.size and _zip_integro(parcial):
                    parcial.replace(destino)
                    log.info("%s: baixado, %d bytes", destino.name, tamanho)
                    return destino
                motivo = f"{tamanho} de {recurso.size} bytes, ou ZIP corrompido"
            except (OSError, HTTPException) as erro:
                motivo = str(erro) or type(erro).__name__
                tamanho = parcial.stat().st_size if parcial.exists() else 0
                if getattr(erro, "code", None) == 416:  # o servidor recusou a posição pedida
                    etag = None
            if tamanho >= recurso.size:
                etag = None
            recomecos += recomecou
            falhas = 0 if antes < tamanho < recurso.size else falhas + 1
            log.warning("%s: parou em %d bytes: %s", destino.name, tamanho, motivo)
            if tentativas in (falhas, recomecos):
                raise DownloadError(
                    f"Falha ao baixar {recurso.nome!r} depois de {falhas} tentativas seguidas "
                    f"sem progresso e {recomecos} recomeços: {motivo}"
                )
            time.sleep(PAUSA_S)
    finally:
        parcial.unlink(missing_ok=True)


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


def baixar_bases(raw_dir: Path = RAW_DIR, anos: Iterable[int] = ANOS_OPERACOES) -> Path:
    """Baixa as duas bases e só então substitui o manifest. Devolve o caminho dele."""
    recursos = [
        (dataset, recurso)
        for dataset, base in ((DATASET_CADASTRO, "cadastro"), (DATASET_OPERACOES, "operacoes"))
        for recurso in selecionar(listar_recursos(dataset), base, anos)
    ]
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest = raw_dir / MANIFEST
    try:
        anteriores = {i.id: i for i in ler_manifest(manifest)}
    except FileNotFoundError:
        anteriores = {}
    except (ValueError, TypeError):
        log.warning("%s ilegível: baixando tudo de novo", manifest)
        anteriores = {}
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
