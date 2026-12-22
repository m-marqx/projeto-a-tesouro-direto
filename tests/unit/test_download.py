import errno
import json
import shutil
from collections.abc import Iterator
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from projeto_a import download
from projeto_a.config import DATASET_CADASTRO, DATASET_OPERACOES
from projeto_a.download import (
    DownloadError,
    ItemManifest,
    PortalError,
    Recurso,
    baixar,
    baixar_bases,
    gravar_manifest,
    listar_recursos,
    selecionar,
)
from tests.fixtures.portal_falso import PortalFalso, portal_falso

NOME_2026 = "Operações do Tesouro Direto de 2026"
CADASTRO = "cadastro2026.zip"
OPERACOES = "operacoes2026.zip"


@pytest.fixture
def portal(monkeypatch: pytest.MonkeyPatch) -> Iterator[PortalFalso]:
    with portal_falso() as falso:
        monkeypatch.setattr(download, "API_URL", falso.api)
        falso.publicar(
            DATASET_CADASTRO, "Investidores do Tesouro Direto de 2026", CADASTRO, b"cadastro v1"
        )
        falso.publicar(DATASET_OPERACOES, NOME_2026, OPERACOES, b"operacoes v1")
        yield falso


def recurso_operacoes() -> Recurso:
    return listar_recursos(DATASET_OPERACOES)[0]


def item(recurso: Recurso, conteudo: bytes) -> ItemManifest:
    return ItemManifest(
        dataset=DATASET_OPERACOES,
        id=recurso.id,
        nome=recurso.nome,
        url=recurso.url,
        size=recurso.size,
        last_modified=recurso.last_modified,
        sha256=sha256(conteudo).hexdigest(),
    )


# ING-01


def test_listar_recursos_le_os_campos_da_api(portal: PortalFalso) -> None:
    assert listar_recursos(DATASET_OPERACOES) == [
        Recurso(
            id="id-operacoes2026.zip",
            nome=NOME_2026,
            formato="ZIP",
            url=f"{portal.raiz}/{OPERACOES}",
            size=12,
            last_modified="2026-12-05T13:00:00",
        )
    ]


def test_selecionar_so_zip_e_so_anos_do_projeto_nas_operacoes() -> None:
    def recursos(nomes: list[str]) -> list[Recurso]:
        return [
            Recurso(f"{nome}-{formato}", nome, formato, "http://x/a", 1, None)
            for nome in nomes
            for formato in ("CSV", "ZIP", "GZ", "PDF")
        ]

    cadastro = ["Investidores até 2017", *(f"Investidores de {a}" for a in range(2018, 2028))]
    operacoes = [f"Operações de {a}" for a in range(2022, 2028)] + ["Operações - base completa"]

    escolhidos = selecionar(recursos(cadastro), "cadastro")
    assert [(r.nome, r.formato) for r in escolhidos] == [(nome, "ZIP") for nome in cadastro]
    escolhidos = selecionar(recursos(operacoes), "operacoes")
    assert [(r.nome, r.formato) for r in escolhidos] == [
        (f"Operações de {a}", "ZIP") for a in (2023, 2024, 2025, 2026)
    ]


# ING-02


def test_segunda_execucao_nao_baixa_conteudo_e_repete_o_manifest(
    portal: PortalFalso, tmp_path: Path
) -> None:
    manifest = baixar_bases(tmp_path)
    antes = manifest.read_bytes()
    assert sorted(portal.downloads) == [CADASTRO, OPERACOES]

    baixar_bases(tmp_path)
    assert sorted(portal.downloads) == [CADASTRO, OPERACOES]
    assert manifest.read_bytes() == antes
    assert portal.consultas == [DATASET_CADASTRO, DATASET_OPERACOES] * 2


def test_atualizacao_de_mesmo_tamanho_baixa_de_novo(portal: PortalFalso, tmp_path: Path) -> None:
    manifest = baixar_bases(tmp_path)
    portal.publicar(DATASET_OPERACOES, NOME_2026, OPERACOES, b"operacoes v2", "2027-01-05T00:00:00")
    portal.downloads.clear()

    baixar_bases(tmp_path)

    assert portal.downloads == [OPERACOES]
    assert (tmp_path / OPERACOES).read_bytes() == b"operacoes v2"
    novo = next(i for i in json.loads(manifest.read_bytes()) if i["nome"] == NOME_2026)
    assert novo["sha256"] == sha256(b"operacoes v2").hexdigest()
    assert novo["last_modified"] == "2027-01-05T00:00:00"


def test_manifest_ausente_exige_download(portal: PortalFalso, tmp_path: Path) -> None:
    baixar_bases(tmp_path).unlink()
    portal.downloads.clear()
    baixar_bases(tmp_path)
    assert sorted(portal.downloads) == [CADASTRO, OPERACOES]


def test_last_modified_ausente_exige_download(portal: PortalFalso, tmp_path: Path) -> None:
    portal.publicar(DATASET_OPERACOES, NOME_2026, OPERACOES, b"operacoes v1", last_modified=None)
    baixar_bases(tmp_path)
    portal.downloads.clear()
    baixar_bases(tmp_path)
    assert portal.downloads == [OPERACOES]


@pytest.mark.parametrize("local", [b"operacoes vX", b"operacoes", None])
def test_conteudo_local_divergente_exige_download(
    portal: PortalFalso, tmp_path: Path, local: bytes | None
) -> None:
    baixar_bases(tmp_path)
    arquivo = tmp_path / OPERACOES
    arquivo.unlink() if local is None else arquivo.write_bytes(local)
    portal.downloads.clear()

    baixar_bases(tmp_path)

    assert portal.downloads == [OPERACOES]
    assert arquivo.read_bytes() == b"operacoes v1"


@pytest.mark.parametrize(
    "diferenca",
    [
        {},
        {"id": "outro"},
        {"url": "http://outro/operacoes2026.zip"},
        {"size": 11},
        {"last_modified": "2026-11-05T13:00:00"},
        {"sha256": "0" * 64},
    ],
)
def test_reutiliza_so_se_toda_a_entrada_anterior_coincide(
    portal: PortalFalso, tmp_path: Path, diferenca: dict[str, object]
) -> None:
    recurso = recurso_operacoes()
    destino = tmp_path / OPERACOES
    destino.write_bytes(b"operacoes v1")
    anterior = replace(item(recurso, b"operacoes v1"), **diferenca)

    assert baixar(recurso, destino, anterior) == destino
    assert portal.downloads == ([OPERACOES] if diferenca else [])


# ING-03


def test_tamanho_errado_duas_vezes_e_certo_na_terceira(portal: PortalFalso, tmp_path: Path) -> None:
    portal.corpos[OPERACOES] = [b"oper", b"operacoes v1 com sobra", b"operacoes v1"]
    destino = baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert portal.downloads == [OPERACOES] * 3
    assert destino.read_bytes() == b"operacoes v1"
    assert list(tmp_path.iterdir()) == [destino]


def test_tres_falhas_levantam_download_error(portal: PortalFalso, tmp_path: Path) -> None:
    portal.corpos[OPERACOES] = [b"oper"]
    with pytest.raises(DownloadError, match=NOME_2026):
        baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert portal.downloads == [OPERACOES] * 3
    assert list(tmp_path.iterdir()) == []


def test_disco_cheio_apaga_o_temporario(
    portal: PortalFalso, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recurso = recurso_operacoes()

    def disco_cheio(origem: object, saida: object, *args: object) -> None:
        saida.write(b"oper")
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(shutil, "copyfileobj", disco_cheio)
    with pytest.raises(DownloadError, match=f"{NOME_2026}.*No space left"):
        baixar(recurso, tmp_path / OPERACOES)
    assert list(tmp_path.iterdir()) == []


# ING-04


def test_manifest_tem_todos_os_campos_em_ordem_de_nome(portal: PortalFalso, tmp_path: Path) -> None:
    portal.publicar(DATASET_CADASTRO, "Investidores até 2017", "ate2017.zip", b"antigo", None)
    manifest = baixar_bases(tmp_path)
    assert manifest == tmp_path / "manifest.json"
    assert json.loads(manifest.read_bytes()) == [
        {
            "dataset": dataset,
            "id": f"id-{arquivo}",
            "nome": nome,
            "url": f"{portal.raiz}/{arquivo}",
            "size": len(corpo),
            "last_modified": modificado,
            "sha256": sha256(corpo).hexdigest(),
        }
        for dataset, nome, arquivo, corpo, modificado in [
            (DATASET_CADASTRO, "Investidores até 2017", "ate2017.zip", b"antigo", None),
            (
                DATASET_CADASTRO,
                "Investidores do Tesouro Direto de 2026",
                CADASTRO,
                b"cadastro v1",
                "2026-12-05T13:00:00",
            ),
            (DATASET_OPERACOES, NOME_2026, OPERACOES, b"operacoes v1", "2026-12-05T13:00:00"),
        ]
    ]


def test_falha_na_atualizacao_preserva_manifest_e_arquivo_anterior(
    portal: PortalFalso, tmp_path: Path
) -> None:
    manifest = baixar_bases(tmp_path)
    antes = manifest.read_bytes()
    # O cadastro atualiza bem e as operações falham: o manifest não pode misturar as versões.
    portal.publicar(
        DATASET_CADASTRO,
        "Investidores do Tesouro Direto de 2026",
        CADASTRO,
        b"cadastro v2",
        "2027-01-05T00:00:00",
    )
    portal.publicar(DATASET_OPERACOES, NOME_2026, OPERACOES, b"operacoes v2", "2027-01-05T00:00:00")
    portal.corpos[OPERACOES] = [b"oper"]

    with pytest.raises(DownloadError):
        baixar_bases(tmp_path)

    assert manifest.read_bytes() == antes
    assert (tmp_path / OPERACOES).read_bytes() == b"operacoes v1"
    assert not list(tmp_path.glob("*.part"))

    # Com o portal normalizado, a execução seguinte leva tudo à versão nova.
    portal.corpos[OPERACOES] = [b"operacoes v2"]
    baixar_bases(tmp_path)
    assert {i["sha256"] for i in json.loads(manifest.read_bytes())} == {
        sha256(b"cadastro v2").hexdigest(),
        sha256(b"operacoes v2").hexdigest(),
    }


def test_falha_antes_de_substituir_preserva_o_manifest(
    portal: PortalFalso, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = baixar_bases(tmp_path)
    antes = manifest.read_bytes()

    def falha(self: Path, destino: Path) -> None:
        raise OSError("falha ao substituir")

    monkeypatch.setattr(Path, "replace", falha)
    with pytest.raises(OSError, match="falha ao substituir"):
        gravar_manifest([], manifest)
    assert manifest.read_bytes() == antes
    assert not list(tmp_path.glob("*.part"))


# ING-05


@pytest.mark.parametrize(("status", "sucesso"), [(500, True), (200, False)])
def test_api_com_erro_cita_url_e_status_e_preserva_arquivos(
    portal: PortalFalso, tmp_path: Path, status: int, sucesso: bool
) -> None:
    baixar_bases(tmp_path)
    antes = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    portal.status, portal.sucesso = status, sucesso
    portal.downloads.clear()

    with pytest.raises(PortalError) as erro:
        baixar_bases(tmp_path)

    url = f"{portal.api}?id={DATASET_CADASTRO}"
    assert (erro.value.url, erro.value.status) == (url, status)
    assert url in str(erro.value)
    assert str(status) in str(erro.value)
    assert portal.downloads == []
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == antes


def test_api_que_nao_responde_levanta_portal_error(monkeypatch: pytest.MonkeyPatch) -> None:
    with portal_falso() as falso:
        fora_do_ar = falso.api
    monkeypatch.setattr(download, "API_URL", fora_do_ar)
    with pytest.raises(PortalError, match="package_show") as erro:
        listar_recursos(DATASET_CADASTRO)
    assert erro.value.status is None
