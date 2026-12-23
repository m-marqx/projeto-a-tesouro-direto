"""Composição, saídas e canal no corte 2024-05-31, com valores calculados à mão."""

from decimal import Decimal

import pytest
from sqlalchemy import Connection

from projeto_a.cortes import gravar_cortes
from projeto_a.variaveis import criar_tabelas
from tests.fixtures.sintetico import Linha, investidor, operacao
from tests.integration.conftest import Preparar, linhas_do_corte

pytestmark = pytest.mark.integration

FAMILIAS = ("selic", "prefixado", "ipca", "ntnb1", "outros")


def compra(codigo: str, titulo: str, valor: str, canal: str = "S") -> Linha:
    return operacao(codigo, "10/01/2024", titulo, valor_operacao=valor, canal=canal)


@pytest.fixture
def construir(conn: Connection, preparar_carga: Preparar) -> Preparar:
    def _construir(operacoes: list[Linha]) -> None:
        preparar_carga(operacoes, [investidor(c) for c in {linha[0] for linha in operacoes}])
        gravar_cortes(conn)
        criar_tabelas(conn)

    return _construir


def participacoes(linha: dict[str, object]) -> list[object]:
    return [linha[f"part_{familia}_12m"] for familia in FAMILIAS]


def test_composicao_saidas_e_canal(conn: Connection, construir: Preparar) -> None:
    construir(
        [
            compra("a", "Tesouro Selic", "100,00", "H"),
            compra("a", "Tesouro Prefixado", "100,00", "H"),
            compra("a", "Tesouro Prefixado com Juros Semestrais", "100,00", "H"),
            compra("a", "Tesouro IPCA+", "50,00", "H"),
            compra("a", "Tesouro RendA+ Aposentadoria Extra", "100,00", "H"),
            compra("a", "Tesouro IGPM+ com Juros Semestrais", "50,00", "H"),
            # Saídas em dois dias. O depósito não é saída, mas conta no canal.
            operacao("a", "10/01/2024", tipo="V", valor_operacao="300,00", canal="H"),
            operacao("a", "10/01/2024", tipo="R", valor_operacao="40,50"),
            operacao("a", "31/05/2024", "Tesouro Educa+", tipo="V", valor_operacao="10,00"),
            operacao("a", "12/01/2024", tipo="D", valor_operacao="999,00"),
            # Fora do histórico, dos dois lados.
            *(
                operacao("a", dia, "Tesouro IPCA+ com Juros Semestrais", tipo=tipo, canal="H")
                for dia in ("31/05/2023", "01/06/2024")
                for tipo in "CV"
            ),
        ]
    )
    linha = linhas_do_corte(conn, "diversidade_saidas_canal")["a"]
    assert linha == {
        "n_tipos_titulo_12m": 6,
        "part_selic_12m": 0.2,
        "part_prefixado_12m": 0.4,
        "part_ipca_12m": 0.1,
        "part_ntnb1_12m": 0.2,
        "part_outros_12m": 0.1,
        "n_dias_saida_12m": 2,
        "valor_saidas_12m": Decimal("350.50"),
        "prop_homebroker_12m": 0.7,
    }


@pytest.mark.parametrize(
    ("valores", "esperadas", "total"),
    [
        (("100,00", "-20,00"), [1, 0, 0, 0, 0], 80),
        (("100,00", "-100,00"), [1, 0, 0, 0, 0], 0),
        (("0,00", "0,00"), [0] * 5, 0),
        (("-10,00", "-20,00"), [0] * 5, -30),
    ],
)
def test_participacoes_usam_so_a_parte_positiva(
    conn: Connection,
    construir: Preparar,
    valores: tuple[str, str],
    esperadas: list[int],
    total: int,
) -> None:
    construir(
        [
            compra("a", "Tesouro Selic", valores[0]),
            compra("a", "Tesouro Prefixado", valores[1]),
            # Só esta compra zerada depois do corte: vale para o alvo.
            operacao("a", "01/06/2024", valor_operacao="0,00"),
        ]
    )
    linha = linhas_do_corte(conn, "diversidade_saidas_canal")["a"]
    assert participacoes(linha) == esperadas
    assert linha["n_tipos_titulo_12m"] == 2
    rfv = linhas_do_corte(conn, "rfv")["a"]
    assert (rfv["n_dias_compra_12m"], rfv["valor_compras_12m"]) == (1, total)
    assert linhas_do_corte(conn, "populacao")["a"]["alvo"] == 0


@pytest.mark.parametrize(("tipo", "dias", "valor"), [("V", 1, 70), ("R", 1, 70), ("D", 0, 0)])
def test_retirada_e_venda_sao_saida_e_deposito_nao(
    conn: Connection, construir: Preparar, tipo: str, dias: int, valor: int
) -> None:
    construir(
        [
            compra("a", "Tesouro Selic", "100,00"),
            operacao("a", "10/02/2024", tipo=tipo, valor_operacao="70,00"),
        ]
    )
    linha = linhas_do_corte(conn, "diversidade_saidas_canal")["a"]
    assert (linha["n_dias_saida_12m"], linha["valor_saidas_12m"]) == (dias, valor)
    assert participacoes(linha) == [1, 0, 0, 0, 0]
    assert linha["prop_homebroker_12m"] == 0
