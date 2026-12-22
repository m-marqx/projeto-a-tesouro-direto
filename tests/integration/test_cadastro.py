from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from projeto_a.carga import carregar_investidores, limpar_cadastro
from projeto_a.db import CABECALHO_INVESTIDORES
from tests.fixtures.sintetico import (
    Linha,
    codigos_na_amostra,
    csv_bytes,
    empresa,
    gravar_zip,
    investidor,
)

pytestmark = pytest.mark.integration

Relatorio = dict[tuple[str, str], object]
Carregar = Callable[[dict[str, list[Linha]]], Relatorio]
A, B, C, D, E, F = codigos_na_amostra(6)


@pytest.fixture
def carregar(engine: Engine, tmp_path: Path) -> Carregar:
    """Carrega um ZIP por arquivo, limpa o cadastro e devolve o relatório."""

    def _carregar(arquivos: dict[str, list[Linha]]) -> Relatorio:
        relatorio = []
        for nome, linhas in arquivos.items():
            conteudo = csv_bytes(CABECALHO_INVESTIDORES, linhas)
            caminho = gravar_zip(tmp_path / nome, {"a.csv": conteudo})
            relatorio += carregar_investidores(engine, caminho, 10)
        with engine.begin() as conn:
            relatorio += limpar_cadastro(conn)
        return {(linha.checagem, linha.chave): linha.valor for linha in relatorio}

    return _carregar


def consultar(engine: Engine, sql: str) -> list[Sequence[object]]:
    with engine.connect() as conn:
        return [tuple(linha) for linha in conn.execute(text(sql))]


def test_duplicata_exata_entre_arquivos_sai_e_instituicoes_diferentes_ficam(
    engine: Engine, carregar: Carregar
) -> None:
    linha = investidor(A, "10/02/2018")
    outra_instituicao = investidor(A, "11/02/2018")
    relatorio = carregar({"2018.zip": [linha, outra_instituicao], "2019.zip": [linha]})
    assert relatorio["duplicatas_removidas", "cadastro"] == 1
    assert consultar(engine, "SELECT * FROM investidores ORDER BY data_adesao") == [
        (A, date(2018, 2, dia), "Solteiro(a)", "F", "PROFISSAO SINTETICA", 45, "SP", "SÃO PAULO")
        + ("BRASIL", "A", "S")
        for dia in (10, 11)
    ]


def test_linhas_que_diferem_em_uma_so_coluna_nao_sao_duplicatas(
    engine: Engine, carregar: Carregar
) -> None:
    base = investidor(A)
    outros = ["11/02/2020", "Casado(a)", "M", "OUTRA", "046", "RJ", "RIO", "CHILE", "D", "N"]
    variantes = [[*base[:i], valor, *base[i + 1 :]] for i, valor in enumerate(outros, start=1)]
    relatorio = carregar({"2020.zip": [base, *variantes]})
    assert relatorio["duplicatas_removidas", "cadastro"] == 0
    assert consultar(engine, "SELECT count(*) FROM investidores") == [(11,)]


@pytest.mark.parametrize(
    ("coluna", "textos"),
    [
        ("idade", ("00*", "")),
        ("idade", ("001", "002")),
        ("idade", ("45", "045")),
        ("operou", ("S", "S ")),
    ],
)
def test_textos_de_origem_diferentes_que_a_tipagem_iguala_ficam(
    engine: Engine, carregar: Carregar, coluna: str, textos: tuple[str, str]
) -> None:
    linhas = [investidor(A, **{coluna: texto}) for texto in textos]
    relatorio = carregar({"2018.zip": linhas, "2019.zip": linhas})
    assert consultar(engine, "SELECT count(*) FROM investidores") == [(2,)]
    # Só saem as cópias exatas do segundo arquivo.
    assert relatorio["duplicatas_removidas", "cadastro"] == 2


def test_idade_00_vira_nulo_e_data_ou_idade_invalida_fica_fora(
    engine: Engine, carregar: Carregar
) -> None:
    relatorio = carregar(
        {
            "2020.zip": [
                investidor(A, idade="00*"),
                investidor(B, idade="045"),
                investidor(E, idade="007"),
                investidor(C, idade=""),
                investidor(F, idade='""'),
                investidor(D, idade="4x"),
                investidor(D, idade="1234"),
                investidor(D, adesao="31/02/2020"),
                investidor("6", idade="00*"),  # fora da amostra
            ]
        }
    )
    assert dict(consultar(engine, "SELECT codigo_investidor, idade FROM investidores")) == {
        A: None,
        B: 45,
        C: None,
        E: None,
        F: None,
    }
    assert relatorio["linhas_carregadas", "2020.zip"] == 5
    assert relatorio["idade_00", "2020.zip"] == 2
    assert relatorio["linhas_invalidas", "2020.zip/idade"] == 2
    assert relatorio["linhas_invalidas", "2020.zip/data_adesao"] == 1


def test_classe_por_codigo(engine: Engine, carregar: Carregar) -> None:
    na = "Não se aplica"
    relatorio = carregar(
        {
            # A empresa tem outra linha de pessoa: basta uma linha com os três sinais.
            "ate2017.zip": [empresa(A), investidor(A, "10/02/2015")],
            "2018.zip": [
                investidor(B, "01/01/1900", genero="N"),
                investidor(C, "01/01/1900", profissao=na),
                investidor(D, "10/02/2018", genero="N", profissao=na),
                # Os três sinais em linhas diferentes não fazem uma empresa.
                investidor(E, "01/01/1900", genero="M"),
                investidor(E, "10/02/2018", genero="N", profissao=na),
                investidor(F, "10/02/2018"),
                investidor(F, "01/01/1901"),
            ],
        }
    )
    classes = dict(consultar(engine, "SELECT * FROM entidades"))
    assert classes == {A: "pj", B: "pf", C: "pf", D: "pf", E: "pf", F: "pf"}
    por_classe = {k[1]: v for k, v in relatorio.items() if k[0] == "codigos_por_classe"}
    assert por_classe == {"pf": 5, "pj": 1}
    consulta = f"SELECT count(*) FROM investidores WHERE codigo_investidor = '{F}'"
    assert consultar(engine, consulta) == [(2,)]


def test_adesao_em_1900_vira_nula_e_a_linha_fica(engine: Engine, carregar: Carregar) -> None:
    linhas = [investidor(A, "01/01/1900"), investidor(A, "10/02/2018"), investidor(B, "01/01/1901")]
    carregar({"2018.zip": linhas})
    consulta = "SELECT codigo_investidor, data_adesao::text FROM investidores ORDER BY 1, 2"
    esperado = [(A, "2018-02-10"), (A, None), (B, "1901-01-01")]
    assert sorted(consultar(engine, consulta), key=str) == sorted(esperado, key=str)


def test_recarregar_o_cadastro_e_idempotente(engine: Engine, carregar: Carregar) -> None:
    arquivos = {"2018.zip": [investidor(A)], "2019.zip": [investidor(B), investidor(B)]}
    primeira = carregar(arquivos)
    assert carregar(arquivos) == primeira
    assert primeira["duplicatas_removidas", "cadastro"] == 1
    assert consultar(engine, "SELECT count(*) FROM investidores_bruto") == [(3,)]
