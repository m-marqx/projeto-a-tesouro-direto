from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from projeto_a.carga import carregar_operacoes
from projeto_a.db import CABECALHO_OPERACOES
from projeto_a.qualidade import ChecagemFalhou
from tests.fixtures.sintetico import Linha, csv_bytes, gravar_zip, operacao

pytestmark = pytest.mark.integration

ARQUIVO = "operacoes2026.zip"
Carregar = Callable[..., dict[tuple[str, str], object]]


@pytest.fixture
def carregar(engine: Engine, tmp_path: Path) -> Carregar:
    def _carregar(
        linhas: list[Linha], pct: int = 10, arquivo: str = ARQUIVO
    ) -> dict[tuple[str, str], object]:
        conteudo = csv_bytes(CABECALHO_OPERACOES, linhas)
        caminho = gravar_zip(tmp_path / arquivo, {"a.csv": conteudo})
        relatorio = carregar_operacoes(engine, caminho, pct)
        return {(linha.checagem, linha.chave): linha.valor for linha in relatorio}

    return _carregar


def consultar(engine: Engine, sql: str) -> list[Sequence[object]]:
    with engine.connect() as conn:
        return [tuple(linha) for linha in conn.execute(text(sql))]


def test_converte_datas_e_virgula_decimal(engine: Engine, carregar: Carregar) -> None:
    relatorio = carregar(
        [
            operacao(
                "3",
                "13/05/2026",
                "Tesouro Prefixado",
                "01/01/2029",
                quantidade="0,15",
                valor_titulo="8903,20",
                valor_operacao="1335,48",
                tipo="V",
                canal="H",
            )
        ]
    )
    assert consultar(engine, "SELECT * FROM operacoes") == [
        (
            "3",
            date(2026, 5, 13),
            "Tesouro Prefixado",
            "prefixado",
            date(2029, 1, 1),
            Decimal("0.15"),
            Decimal("8903.20"),
            Decimal("1335.48"),
            "V",
            "H",
            ARQUIVO,
        )
    ]
    assert relatorio["linhas_carregadas", ARQUIVO] == 1


def test_data_ou_numero_invalido_fica_fora_e_conta_por_coluna(
    engine: Engine, carregar: Carregar
) -> None:
    relatorio = carregar(
        [
            operacao(valor_operacao="1,00"),
            operacao(data="31/02/2026"),
            operacao(data="2026-05-13"),
            operacao(data="13-05-2026"),
            operacao(data=""),
            operacao(vencimento="01/13/2029"),
            operacao(quantidade="1.5"),
            operacao(valor_titulo="abc"),
            operacao(valor_operacao="1" * 17),
            # Dois campos inválidos na mesma linha contam nas duas colunas.
            operacao(data="31/02/2026", valor_operacao="x"),
            # Fora da amostra (bucket 1234): não entra nem conta.
            operacao("6", data="31/02/2026"),
        ]
    )
    assert {k[1]: v for k, v in relatorio.items() if k[0] == "linhas_invalidas"} == {
        f"{ARQUIVO}/data_operacao": 5,
        f"{ARQUIVO}/vencimento": 1,
        f"{ARQUIVO}/quantidade": 1,
        f"{ARQUIVO}/valor_titulo": 1,
        f"{ARQUIVO}/valor_operacao": 2,
    }
    assert consultar(engine, "SELECT valor_operacao FROM operacoes") == [(Decimal("1.00"),)]


def test_so_codigos_da_amostra_entram(engine: Engine, carregar: Carregar) -> None:
    # Buckets: 3 → 45, 24384 → 999, 12974 → 1000, 6 → 1234, 2317 → 9009.
    linhas = [operacao(c) for c in ("3", "24384", "12974", "6", "2317")]
    consulta = "SELECT codigo_investidor FROM operacoes ORDER BY codigo_investidor"

    carregar(linhas, pct=10)
    assert consultar(engine, consulta) == [("24384",), ("3",)]
    carregar(linhas, pct=20)
    assert consultar(engine, consulta) == [("12974",), ("24384",), ("3",), ("6",)]


def test_familia_pelo_nome_do_titulo(engine: Engine, carregar: Carregar) -> None:
    esperado = {
        "NTN-B1": "ntnb1",
        "Tesouro RendA+ Aposentadoria Extra": "ntnb1",
        "Tesouro Educa+": "ntnb1",
        "Tesouro IGPM+ com Juros Semestrais": "outros",
        "Tesouro IPCA+": "ipca",
        "Tesouro IPCA+ com Juros Semestrais": "ipca",
        "Tesouro Prefixado com Juros Semestrais": "prefixado",
        "Tesouro Selic": "selic",
        "TESOURO SELIC": "selic",
    }
    carregar([operacao(titulo=titulo) for titulo in esperado])
    assert dict(consultar(engine, "SELECT tipo_titulo, familia FROM operacoes")) == esperado


def test_titulo_desconhecido_para_e_preserva_as_operacoes(
    engine: Engine, carregar: Carregar
) -> None:
    carregar([operacao(valor_operacao="111,00")])
    antes = consultar(engine, "SELECT * FROM operacoes")

    with pytest.raises(ChecagemFalhou) as erro:
        carregar(
            [
                operacao(valor_operacao="222,00"),
                operacao(titulo="Tesouro Novo XYZ"),
                operacao(titulo="Tesouro Outro"),
                operacao(titulo=""),
            ]
        )

    for trecho in (ARQUIVO, "Tesouro Novo XYZ", "Tesouro Outro", "(vazio)"):
        assert trecho in str(erro.value)
    assert consultar(engine, "SELECT * FROM operacoes") == antes

    # QUA-04 vale para os códigos da amostra; o código 6 está fora dela.
    relatorio = carregar([operacao(), operacao("6", titulo="Tesouro Novo XYZ")])
    assert relatorio["titulos_desconhecidos", ARQUIVO] == 0


def test_tipo_e_canal_fora_do_dominio_ficam_fora_e_contam(
    engine: Engine, carregar: Carregar
) -> None:
    relatorio = carregar(
        [
            *(operacao(tipo=tipo) for tipo in "CVRD"),
            operacao(tipo="X"),
            operacao(tipo=""),
            operacao(canal=""),
            operacao(canal="Z"),
            operacao(canal='"H\r"'),  # entre aspas, o COPY mantém o \r no valor
        ]
    )
    assert relatorio["fora_do_dominio", f"{ARQUIVO}/tipo_operacao"] == 2
    assert relatorio["fora_do_dominio", f"{ARQUIVO}/canal"] == 2
    assert consultar(
        engine, "SELECT tipo_operacao, canal FROM operacoes ORDER BY tipo_operacao, canal"
    ) == [("C", "H"), ("C", "S"), ("D", "S"), ("R", "S"), ("V", "S")]


def test_valor_da_operacao_zero_ou_negativo_e_mantido_e_contado(
    engine: Engine, carregar: Carregar
) -> None:
    valores = ["-2,00", "0,00", "0,01"]
    relatorio = carregar([operacao(valor_operacao=v) for v in valores])
    assert relatorio["valor_nao_positivo", ARQUIVO] == 2
    assert consultar(engine, "SELECT valor_operacao FROM operacoes ORDER BY 1") == [
        (Decimal("-2.00"),),
        (Decimal("0.00"),),
        (Decimal("0.01"),),
    ]


def test_recarregar_substitui_so_as_linhas_do_arquivo(engine: Engine, carregar: Carregar) -> None:
    linhas = [operacao(valor_operacao=f"{i},00") for i in range(1, 4)]
    por_arquivo = "SELECT arquivo_origem, count(*) FROM operacoes GROUP BY 1 ORDER BY 1"
    carregar([operacao()], arquivo="operacoes2025.zip")

    primeira = carregar(linhas)
    assert consultar(engine, por_arquivo) == [("operacoes2025.zip", 1), (ARQUIVO, 3)]
    assert carregar(linhas) == primeira
    assert consultar(engine, por_arquivo) == [("operacoes2025.zip", 1), (ARQUIVO, 3)]

    # Versão nova do arquivo, sem uma das linhas: a antiga não sobra.
    carregar(linhas[1:])
    assert consultar(engine, por_arquivo) == [("operacoes2025.zip", 1), (ARQUIVO, 2)]
    assert consultar(engine, "SELECT count(*) FROM stg_operacoes") == [(0,)]
