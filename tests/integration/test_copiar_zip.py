from collections.abc import Callable
from pathlib import Path
from zipfile import ZipFile

import pytest
from sqlalchemy import Connection, Engine, text

from projeto_a.db import (
    CABECALHO_INVESTIDORES,
    CABECALHO_OPERACOES,
    CargaError,
    copiar_zip,
)
from tests.fixtures.sintetico import Linha, csv_bytes, gravar_zip, investidor, operacao

pytestmark = pytest.mark.integration

LAYOUTS = [
    pytest.param("stg_operacoes", CABECALHO_OPERACOES, operacao, id="operacoes"),
    pytest.param("stg_investidores", CABECALHO_INVESTIDORES, investidor, id="investidores"),
]


def contar(conn: Connection, tabela: str) -> int:
    return conn.scalar(text(f"SELECT count(*) FROM {tabela}"))


def trocar(colunas: list[str], a: str, b: str) -> list[str]:
    return [{a: b, b: a}.get(c, c) for c in colunas]


@pytest.mark.parametrize(("tabela", "cabecalho", "linha"), LAYOUTS)
def test_copia_todas_as_linhas_na_ordem_das_colunas(
    conn: Connection, tmp_path: Path, tabela: str, cabecalho: list[str], linha: Callable[..., Linha]
) -> None:
    # Cerca de 2,5 MiB: passa de um bloco de 1 MiB.
    linhas = [linha(str(i)) for i in range(35_000)]
    caminho = gravar_zip(tmp_path / "a.zip", {"a.csv": csv_bytes(cabecalho, linhas)})

    assert copiar_zip(conn.connection, caminho, tabela, cabecalho) == 35_000

    assert contar(conn, tabela) == 35_000
    ultima = conn.execute(text(f"SELECT * FROM {tabela} WHERE codigo_investidor = '34999'")).one()
    assert list(ultima) == linhas[-1]


@pytest.mark.parametrize(("tabela", "cabecalho", "linha"), LAYOUTS)
def test_coluna_faltante_e_coluna_extra_param_antes_do_copy(
    conn: Connection, tmp_path: Path, tabela: str, cabecalho: list[str], linha: Callable[..., Linha]
) -> None:
    faltante = cabecalho[:3] + cabecalho[4:]
    extra = [*cabecalho, "Coluna Nova"]
    for recebido, trechos in (
        (faltante, [f"faltantes: {cabecalho[3]}", "extras: nenhuma", "posição 4"]),
        (extra, ["faltantes: nenhuma", "extras: Coluna Nova", f"posição {len(extra)}"]),
    ):
        caminho = gravar_zip(tmp_path / "ruim.zip", {"a.csv": csv_bytes(recebido, [linha()])})
        with pytest.raises(CargaError) as erro:
            copiar_zip(conn.connection, caminho, tabela, cabecalho)
        for trecho in ["ruim.zip", *trechos]:
            assert trecho in str(erro.value)
        # Sem rollback: a consulta só funciona se nenhum COPY tiver falhado na transação.
        assert contar(conn, tabela) == 0


@pytest.mark.parametrize(
    ("tabela", "cabecalho", "linha", "a", "b", "posicao"),
    [
        (
            "stg_operacoes",
            CABECALHO_OPERACOES,
            operacao,
            "Valor do Titulo",
            "Valor da Operacao",
            6,
        ),
        ("stg_investidores", CABECALHO_INVESTIDORES, investidor, "Estado Civil", "Genero", 3),
    ],
)
def test_colunas_trocadas_de_posicao_param_antes_do_copy(
    conn: Connection,
    tmp_path: Path,
    tabela: str,
    cabecalho: list[str],
    linha: Callable[..., Linha],
    a: str,
    b: str,
    posicao: int,
) -> None:
    trocado = csv_bytes(trocar(cabecalho, a, b), [linha()])
    caminho = gravar_zip(tmp_path / "trocado.zip", {"a.csv": trocado})
    with pytest.raises(CargaError) as erro:
        copiar_zip(conn.connection, caminho, tabela, cabecalho)
    for trecho in ("trocado.zip", f"posição {posicao}", repr(a), repr(b)):
        assert trecho in str(erro.value)
    assert contar(conn, tabela) == 0


@pytest.mark.parametrize("nomes", [["a.csv", "b.csv"], ["leia-me.txt"]])
def test_zip_sem_exatamente_um_csv_para(conn: Connection, tmp_path: Path, nomes: list[str]) -> None:
    conteudo = csv_bytes(CABECALHO_OPERACOES, [operacao()])
    caminho = gravar_zip(tmp_path / "ruim.zip", dict.fromkeys(nomes, conteudo))
    with pytest.raises(CargaError, match="ruim.zip"):
        copiar_zip(conn.connection, caminho, "stg_operacoes", CABECALHO_OPERACOES)
    assert contar(conn, "stg_operacoes") == 0


def test_csv_em_latin1_para_sem_inserir_nada(engine: Engine, tmp_path: Path) -> None:
    linhas = [investidor(str(i), cidade="SAO PAULO") for i in range(10)]
    linhas.append(investidor("987654", cidade="SÃO PAULO"))
    conteudo = csv_bytes(CABECALHO_INVESTIDORES, linhas, codificacao="latin-1")
    caminho = gravar_zip(tmp_path / "latin.zip", {"a.csv": conteudo})

    with pytest.raises(CargaError, match="latin.zip.*UTF8"), engine.begin() as conn:
        copiar_zip(conn.connection, caminho, "stg_investidores", CABECALHO_INVESTIDORES)

    with engine.connect() as conn:
        assert contar(conn, "stg_investidores") == 0


def test_erro_de_formato_nao_expoe_a_linha_do_investidor(engine: Engine, tmp_path: Path) -> None:
    conteudo = csv_bytes(CABECALHO_OPERACOES, [[*operacao("987654"), "sobra"]])
    caminho = gravar_zip(tmp_path / "ruim.zip", {"a.csv": conteudo})
    with pytest.raises(CargaError, match="ruim.zip") as erro, engine.begin() as conn:
        copiar_zip(conn.connection, caminho, "stg_operacoes", CABECALHO_OPERACOES)
    assert "987654" not in str(erro.value)  # AD-008


def test_cabecalho_em_latin1_para(conn: Connection, tmp_path: Path) -> None:
    cabecalho = ["Código do Investidor", *CABECALHO_OPERACOES[1:]]
    conteudo = csv_bytes(cabecalho, [operacao()], codificacao="latin-1")
    caminho = gravar_zip(tmp_path / "latin.zip", {"a.csv": conteudo})
    with pytest.raises(CargaError, match="latin.zip.*UTF-8"):
        copiar_zip(conn.connection, caminho, "stg_operacoes", CABECALHO_OPERACOES)
    assert contar(conn, "stg_operacoes") == 0


def test_csv_sem_cabecalho_nao_expoe_o_primeiro_investidor(
    conn: Connection, tmp_path: Path
) -> None:
    sem_cabecalho = csv_bytes(investidor("987654", cidade="CIDADE X"), [investidor("3")])
    caminho = gravar_zip(tmp_path / "sem.zip", {"a.csv": sem_cabecalho})
    with pytest.raises(CargaError, match="sem.zip.*não é o cabeçalho") as erro:
        copiar_zip(conn.connection, caminho, "stg_investidores", CABECALHO_INVESTIDORES)
    assert "987654" not in str(erro.value)
    assert "CIDADE X" not in str(erro.value)


def test_zip_corrompido_para_citando_o_arquivo(engine: Engine, tmp_path: Path) -> None:
    conteudo = csv_bytes(CABECALHO_OPERACOES, [operacao(str(i)) for i in range(1000)])
    truncado = gravar_zip(tmp_path / "ruim.zip", {"a.csv": conteudo})
    integro = truncado.read_bytes()
    meio = len(integro) // 2
    central = integro.index(b"PK\x01\x02")
    inicio = 30 + len("a.csv")  # fim do cabeçalho local: aqui o deflate fica inválido
    for bytes_ruins in (
        b"<html>",
        integro[:meio] + b"\0" * 20 + integro[meio + 20 :],
        integro[:inicio] + b"\xff" * 20 + integro[inicio + 20 :],
        integro[: central + 10] + b"\x63" + integro[central + 11 :],  # método desconhecido
        integro[: central + 9]  # nome marcado como UTF-8 (bit 11), mas inválido
        + b"\x08"
        + integro[central + 10 :].replace(b"a.csv", b"\xff.csv"),
    ):
        truncado.write_bytes(bytes_ruins)
        with pytest.raises(CargaError, match="ruim.zip.*corrompido"), engine.begin() as conn:
            copiar_zip(conn.connection, truncado, "stg_operacoes", CABECALHO_OPERACOES)
        with engine.connect() as conn:
            assert contar(conn, "stg_operacoes") == 0


def test_zip_danificado_nao_expoe_bytes_do_csv(conn: Connection, tmp_path: Path) -> None:
    caminho = tmp_path / "ruim.zip"
    with ZipFile(caminho, "w") as pacote:  # sem compressão, os bytes do CSV ficam legíveis
        pacote.writestr("a.csv", csv_bytes(CABECALHO_OPERACOES, [operacao("987654")]))
    danificado = bytearray(caminho.read_bytes())
    danificado[27] = 1  # nome 256 bytes maior: o zipfile lê o CSV como parte do nome
    caminho.write_bytes(danificado)
    with pytest.raises(CargaError, match="ruim.zip.*corrompido") as erro:
        copiar_zip(conn.connection, caminho, "stg_operacoes", CABECALHO_OPERACOES)
    assert "Codigo" not in str(erro.value)
    assert "987654" not in str(erro.value)
    assert erro.value.__cause__ is None


def test_zip_com_posicao_invalida_para_citando_o_arquivo(conn: Connection, tmp_path: Path) -> None:
    caminho = gravar_zip(tmp_path / "ruim.zip", {"a.csv": csv_bytes(CABECALHO_OPERACOES, [])})
    integro = caminho.read_bytes()
    fim = integro.index(b"PK\x05\x06")  # a posição do diretório central fica 16 bytes depois
    posicao = int.from_bytes(integro[fim + 16 : fim + 20], "little") + 100
    caminho.write_bytes(integro[: fim + 16] + posicao.to_bytes(4, "little") + integro[fim + 20 :])
    with pytest.raises(CargaError, match="ruim.zip.*corrompido"):
        copiar_zip(conn.connection, caminho, "stg_operacoes", CABECALHO_OPERACOES)
