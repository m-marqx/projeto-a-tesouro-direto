import errno
import io
import json
import time
from collections.abc import Iterator
from dataclasses import replace
from hashlib import md5, sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo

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


def pacote(texto: str) -> bytes:
    """ZIP sem compressão: textos do mesmo tamanho dão ZIPs do mesmo tamanho."""
    memoria = io.BytesIO()
    with ZipFile(memoria, "w") as arquivo:
        arquivo.writestr(ZipInfo("a.csv"), texto)
    return memoria.getvalue()


V1 = pacote("operacoes v1")
CENTRAL = V1.index(b"PK\x01\x02")  # o método de compressão fica 10 bytes depois
METODO_DESCONHECIDO = V1[: CENTRAL + 10] + b"\x63" + V1[CENTRAL + 11 :]


@pytest.fixture
def portal(monkeypatch: pytest.MonkeyPatch) -> Iterator[PortalFalso]:
    with portal_falso() as falso:
        monkeypatch.setattr(download, "API_URL", falso.api)
        monkeypatch.setattr(download, "PAUSA_S", 0)
        falso.publicar(
            DATASET_CADASTRO,
            "Investidores do Tesouro Direto de 2026",
            CADASTRO,
            pacote("cadastro v1"),
        )
        falso.publicar(DATASET_OPERACOES, NOME_2026, OPERACOES, pacote("operacoes v1"))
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
            size=len(V1),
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

    ate_2027 = selecionar(recursos(operacoes), "operacoes", range(2023, 2028))
    assert [r.nome for r in ate_2027] == [f"Operações de {a}" for a in range(2023, 2028)]
    escolhidos = selecionar(recursos(cadastro), "cadastro", range(2023, 2028))
    assert [r.nome for r in escolhidos] == cadastro


@pytest.mark.parametrize(
    ("argumentos", "baixa_2027"),
    [
        ({}, False),
        ({"anos": (2023, 2024, 2025, 2026)}, False),
        ({"anos": (2023, 2024, 2025, 2026, 2027)}, True),
    ],
    ids=["padrao", "ate_2026", "ate_2027"],
)
def test_baixar_bases_so_baixa_os_anos_pedidos(
    portal: PortalFalso, tmp_path: Path, argumentos: dict[str, tuple[int, ...]], baixa_2027: bool
) -> None:
    operacoes, cadastro = "operacoes2027.zip", "cadastro2027.zip"
    portal.publicar(DATASET_OPERACOES, "Operações de 2027", operacoes, pacote("operacoes 2027"))
    portal.publicar(DATASET_CADASTRO, "Investidores de 2027", cadastro, pacote("cadastro 2027"))

    manifest = baixar_bases(tmp_path, **argumentos)

    # O cadastro vem sempre completo.
    esperados = {CADASTRO, cadastro, OPERACOES, *([operacoes] if baixa_2027 else [])}
    assert set(portal.downloads) == esperados
    assert {i["url"].rsplit("/", 1)[-1] for i in json.loads(manifest.read_bytes())} == esperados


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
    portal.publicar(
        DATASET_OPERACOES, NOME_2026, OPERACOES, pacote("operacoes v2"), "2027-01-05T00:00:00"
    )
    portal.downloads.clear()

    baixar_bases(tmp_path)

    assert portal.downloads == [OPERACOES]
    assert (tmp_path / OPERACOES).read_bytes() == pacote("operacoes v2")
    novo = next(i for i in json.loads(manifest.read_bytes()) if i["nome"] == NOME_2026)
    assert novo["sha256"] == sha256(pacote("operacoes v2")).hexdigest()
    assert novo["last_modified"] == "2027-01-05T00:00:00"


def test_manifest_ausente_exige_download(portal: PortalFalso, tmp_path: Path) -> None:
    baixar_bases(tmp_path).unlink()
    portal.downloads.clear()
    baixar_bases(tmp_path)
    assert sorted(portal.downloads) == [CADASTRO, OPERACOES]


@pytest.mark.parametrize("conteudo", ["{", "[1]", '[{"id": "x"}]'])
def test_manifest_ilegivel_exige_download(
    portal: PortalFalso, tmp_path: Path, conteudo: str
) -> None:
    manifest = baixar_bases(tmp_path)
    antes = manifest.read_bytes()
    manifest.write_text(conteudo, encoding="utf-8")
    portal.downloads.clear()
    baixar_bases(tmp_path)
    assert sorted(portal.downloads) == [CADASTRO, OPERACOES]
    assert manifest.read_bytes() == antes


def test_last_modified_ausente_exige_download(portal: PortalFalso, tmp_path: Path) -> None:
    portal.publicar(
        DATASET_OPERACOES, NOME_2026, OPERACOES, pacote("operacoes v1"), last_modified=None
    )
    baixar_bases(tmp_path)
    portal.downloads.clear()
    baixar_bases(tmp_path)
    assert portal.downloads == [OPERACOES]


@pytest.mark.parametrize("local", [pacote("operacoes vX"), b"operacoes", None])
def test_conteudo_local_divergente_exige_download(
    portal: PortalFalso, tmp_path: Path, local: bytes | None
) -> None:
    baixar_bases(tmp_path)
    arquivo = tmp_path / OPERACOES
    arquivo.unlink() if local is None else arquivo.write_bytes(local)
    portal.downloads.clear()

    baixar_bases(tmp_path)

    assert portal.downloads == [OPERACOES]
    assert arquivo.read_bytes() == pacote("operacoes v1")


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
    destino.write_bytes(pacote("operacoes v1"))
    anterior = replace(item(recurso, pacote("operacoes v1")), **diferenca)

    assert baixar(recurso, destino, anterior) == destino
    assert portal.downloads == ([OPERACOES] if diferenca else [])


# ING-03


def test_tamanho_errado_duas_vezes_e_certo_na_terceira(portal: PortalFalso, tmp_path: Path) -> None:
    portal.corpos[OPERACOES] = [b"oper", pacote("operacoes v1") + b"sobra", pacote("operacoes v1")]
    destino = baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert portal.downloads == [OPERACOES] * 3
    assert destino.read_bytes() == pacote("operacoes v1")
    assert list(tmp_path.iterdir()) == [destino]


def test_tres_falhas_seguidas_sem_progresso_levantam_download_error(
    portal: PortalFalso, tmp_path: Path
) -> None:
    # O primeiro pedido avança 4 bytes; os três seguintes, nada.
    portal.corpos[OPERACOES] = [b"oper"]
    with pytest.raises(DownloadError, match=NOME_2026):
        baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert portal.downloads == [OPERACOES] * 4
    assert list(tmp_path.iterdir()) == []


def test_disco_cheio_apaga_o_temporario(
    portal: PortalFalso, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recurso = recurso_operacoes()
    abrir = Path.open

    class DiscoCheio(io.BytesIO):
        def write(self, *args: object) -> int:
            raise OSError(errno.ENOSPC, "No space left on device")

    def abrir_com_disco_cheio(self: Path, *args: object) -> object:
        arquivo = abrir(self, *args)
        if self.suffix != ".part":
            return arquivo
        arquivo.close()
        return DiscoCheio()

    monkeypatch.setattr(Path, "open", abrir_com_disco_cheio)
    with pytest.raises(DownloadError, match=f"{NOME_2026}.*No space left"):
        baixar(recurso, tmp_path / OPERACOES)
    assert list(tmp_path.iterdir()) == []


# ING-03: retomada


def test_transferencia_cortada_continua_de_onde_parou(portal: PortalFalso, tmp_path: Path) -> None:
    # Mais cortes que o limite de 3: tentativa que avança não conta como falha.
    portal.cortes = [10] * 5
    destino = baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert destino.read_bytes() == V1
    assert portal.intervalos == [None, *(f"bytes={n}-" for n in (10, 20, 30, 40, 50))]
    assert list(tmp_path.iterdir()) == [destino]


def test_tentativa_com_progresso_zera_a_contagem_de_falhas(
    portal: PortalFalso, tmp_path: Path
) -> None:
    portal.cortes = [10, 0, 0, 10, 0, 0]
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1
    portal.cortes = [10, 0, 0, 0]
    with pytest.raises(DownloadError):
        baixar(recurso_operacoes(), tmp_path / OPERACOES)


def test_servidor_que_ignora_range_recomeca_do_zero(portal: PortalFalso, tmp_path: Path) -> None:
    portal.aceita_range = False
    portal.cortes = [10]
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1

    # Cortando sempre no mesmo ponto não há progresso: precisa desistir, não repetir para sempre.
    portal.downloads.clear()
    portal.cortes = [10] * 20
    with pytest.raises(DownloadError):
        baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert portal.downloads == [OPERACOES] * 4


def test_retomada_na_posicao_errada_e_descartada(portal: PortalFalso, tmp_path: Path) -> None:
    portal.deslocamento = 1
    portal.cortes = [10]
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1
    assert portal.intervalos == [None, "bytes=10-", None]


@pytest.mark.parametrize("respeita_if_range", [True, False])
def test_versao_nova_no_meio_nao_mistura_bytes(
    portal: PortalFalso, tmp_path: Path, respeita_if_range: bool
) -> None:
    v2 = pacote("operacoes v2")
    assert len(v2) == len(V1)
    portal.respeita_if_range = respeita_if_range
    portal.corpos[OPERACOES] = [V1, v2]
    portal.cortes = [45]  # depois do texto do ZIP: a mistura teria o tamanho certo
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == v2


def test_retomada_pede_a_mesma_versao(portal: PortalFalso, tmp_path: Path) -> None:
    portal.cortes = [10]
    baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert portal.condicoes == [None, f'"{md5(V1).hexdigest()}"']


def test_versao_nova_nao_gasta_o_limite_de_quem_avanca(portal: PortalFalso, tmp_path: Path) -> None:
    v2 = pacote("operacoes v2")
    portal.corpos[OPERACOES] = [V1, v2]
    portal.cortes = [100] + [15] * 6  # a versão nova só passa do byte 100 no sétimo pedido
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == v2


def test_versao_que_muda_sempre_nao_repete_para_sempre(portal: PortalFalso, tmp_path: Path) -> None:
    v2 = pacote("operacoes v2")
    portal.corpos[OPERACOES] = [V1, V1, v2, v2, V1, V1, v2, v2, V1, V1]
    portal.cortes = [10] * 20
    with pytest.raises(DownloadError, match="3 recomeços"):
        baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert list(tmp_path.iterdir()) == []


def test_range_recusado_recomeca_do_zero(portal: PortalFalso, tmp_path: Path) -> None:
    portal.recusa_range = True
    portal.cortes = [10]
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1
    assert portal.intervalos == [None, "bytes=10-", None]


def test_erro_http_no_meio_mantem_os_bytes(portal: PortalFalso, tmp_path: Path) -> None:
    portal.cortes = [10]
    portal.erros_http = {2: 503}
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1
    assert portal.intervalos == [None, "bytes=10-", "bytes=10-"]


def test_falha_ao_criar_o_temporario_mostra_a_causa(
    portal: PortalFalso, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recurso = recurso_operacoes()
    abrir = Path.open

    def sem_permissao(self: Path, *args: object) -> object:
        if self.suffix == ".part":
            raise PermissionError(errno.EACCES, "Permission denied")
        return abrir(self, *args)

    monkeypatch.setattr(Path, "open", sem_permissao)
    with pytest.raises(DownloadError, match=f"{NOME_2026}.*Permission denied"):
        baixar(recurso, tmp_path / OPERACOES)


def test_sem_etag_nao_ha_retomada(portal: PortalFalso, tmp_path: Path) -> None:
    portal.manda_etag = False
    portal.cortes = [10]
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1
    assert portal.intervalos == [None, None]


def test_sobra_de_execucao_interrompida_nao_e_usada(portal: PortalFalso, tmp_path: Path) -> None:
    (tmp_path / f"{OPERACOES}.part").write_bytes(b"bytes de outra versao")
    portal.cortes = [0]
    assert baixar(recurso_operacoes(), tmp_path / OPERACOES).read_bytes() == V1
    assert portal.intervalos[0] is None


@pytest.mark.parametrize(
    "corpo",
    [
        V1.replace(b"operacoes v1", b"operacoes vX", 1),
        b"x" * len(V1),
        METODO_DESCONHECIDO,
        # Marca o nome do arquivo como UTF-8 (bit 11) e estraga o nome.
        V1[: CENTRAL + 9] + b"\x08" + V1[CENTRAL + 10 :].replace(b"a.csv", b"\xff.csv"),
    ],
    ids=["crc", "nao_e_zip", "metodo_desconhecido", "nome_invalido"],
)
def test_zip_corrompido_do_tamanho_certo_e_recusado(
    portal: PortalFalso, tmp_path: Path, corpo: bytes
) -> None:
    destino = tmp_path / OPERACOES
    destino.write_bytes(b"anterior")
    portal.corpos[OPERACOES] = [corpo]
    with pytest.raises(DownloadError, match="corrompido"):
        baixar(recurso_operacoes(), destino)
    assert portal.downloads == [OPERACOES] * 3
    assert portal.intervalos == [None] * 3
    assert destino.read_bytes() == b"anterior"
    assert list(tmp_path.iterdir()) == [destino]


def test_ha_pausa_entre_tentativas(
    portal: PortalFalso, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pausas: list[float] = []
    monkeypatch.setattr(download, "PAUSA_S", 5)
    monkeypatch.setattr(time, "sleep", pausas.append)
    portal.cortes = [10, 10]
    baixar(recurso_operacoes(), tmp_path / OPERACOES)
    assert pausas == [5, 5]


def test_recurso_sem_formato_e_ignorado(portal: PortalFalso) -> None:
    portal.recursos[DATASET_OPERACOES][0]["format"] = None
    assert [r.formato for r in listar_recursos(DATASET_OPERACOES)][0] == ""


# ING-04


def test_manifest_tem_todos_os_campos_em_ordem_de_nome(portal: PortalFalso, tmp_path: Path) -> None:
    portal.publicar(
        DATASET_CADASTRO, "Investidores até 2017", "ate2017.zip", pacote("antigo"), None
    )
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
            (DATASET_CADASTRO, "Investidores até 2017", "ate2017.zip", pacote("antigo"), None),
            (
                DATASET_CADASTRO,
                "Investidores do Tesouro Direto de 2026",
                CADASTRO,
                pacote("cadastro v1"),
                "2026-12-05T13:00:00",
            ),
            (
                DATASET_OPERACOES,
                NOME_2026,
                OPERACOES,
                pacote("operacoes v1"),
                "2026-12-05T13:00:00",
            ),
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
        pacote("cadastro v2"),
        "2027-01-05T00:00:00",
    )
    portal.publicar(
        DATASET_OPERACOES, NOME_2026, OPERACOES, pacote("operacoes v2"), "2027-01-05T00:00:00"
    )
    portal.corpos[OPERACOES] = [b"oper"]

    with pytest.raises(DownloadError):
        baixar_bases(tmp_path)

    assert manifest.read_bytes() == antes
    assert (tmp_path / OPERACOES).read_bytes() == pacote("operacoes v1")
    assert not list(tmp_path.glob("*.part"))

    # Com o portal normalizado, a execução seguinte leva tudo à versão nova.
    portal.corpos[OPERACOES] = [pacote("operacoes v2")]
    baixar_bases(tmp_path)
    assert {i["sha256"] for i in json.loads(manifest.read_bytes())} == {
        sha256(pacote("cadastro v2")).hexdigest(),
        sha256(pacote("operacoes v2")).hexdigest(),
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
