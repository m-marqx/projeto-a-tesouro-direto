"""Recência, frequência e valor no corte 2023-12-31, com valores calculados à mão.

J_3 = (2023-09-30, corte], J_6 = (2023-06-30, corte], J_12 = (2022-12-31, corte].
"""

from decimal import Decimal

import pytest
from sqlalchemy import Connection

from projeto_a.cortes import gravar_cortes
from projeto_a.variaveis import criar_tabelas
from tests.fixtures.sintetico import investidor, operacao
from tests.integration.conftest import Preparar, linhas_do_corte

pytestmark = pytest.mark.integration


@pytest.fixture
def rfv(conn: Connection, preparar_carga: Preparar) -> dict[str, dict[str, object]]:
    def compra(codigo: str, data: str, valor: str) -> list[str]:
        return operacao(codigo, data, valor_operacao=valor)

    preparar_carga(
        [
            # Nas fronteiras: cada compra em cima do início fica fora da janela.
            compra("fronteiras", "31/12/2022", "1000,00"),
            compra("fronteiras", "30/06/2023", "5,00"),
            compra("fronteiras", "01/07/2023", "7,00"),
            compra("fronteiras", "30/09/2023", "10,00"),
            compra("fronteiras", "01/10/2023", "20,00"),
            # Duas linhas no mesmo dia, uma delas do Selic com preço zero.
            compra("fronteiras", "31/12/2023", "49,50"),
            operacao(
                "fronteiras", "31/12/2023", "Tesouro Selic", valor_titulo="0,00",
                valor_operacao="100,50",
            ),
            compra("fronteiras", "01/01/2024", "5000,00"),
            operacao("fronteiras", "30/12/2023", tipo="V", valor_operacao="900,00"),
            compra("antigo", "01/01/2023", "300,00"),
            operacao("antigo", "20/12/2023", tipo="R", valor_operacao="300,00"),
            compra("com_negativa", "15/12/2023", "100,00"),
            compra("com_negativa", "16/12/2023", "-20,00"),
        ],
        [investidor(c) for c in ("fronteiras", "antigo", "com_negativa")],
    )  # fmt: skip
    gravar_cortes(conn)
    criar_tabelas(conn)
    return linhas_do_corte(conn, "rfv")


def test_fronteiras_das_janelas_e_linhas_do_mesmo_dia(rfv: dict[str, dict[str, object]]) -> None:
    assert rfv["fronteiras"] == {
        "dias_desde_ultima_compra": 0,
        "n_dias_compra_3m": 2,
        "n_dias_compra_6m": 4,
        "n_dias_compra_12m": 5,
        "valor_compras_3m": Decimal("170.00"),
        "valor_compras_6m": Decimal("187.00"),
        "valor_compras_12m": Decimal("192.00"),
    }


def test_sem_compra_em_3_e_6_meses_da_zero(rfv: dict[str, dict[str, object]]) -> None:
    assert rfv["antigo"] == {
        "dias_desde_ultima_compra": 364,
        "n_dias_compra_3m": 0,
        "n_dias_compra_6m": 0,
        "n_dias_compra_12m": 1,
        "valor_compras_3m": 0,
        "valor_compras_6m": 0,
        "valor_compras_12m": Decimal("300.00"),
    }


def test_compra_negativa_conta_o_dia_e_preserva_o_sinal(rfv: dict[str, dict[str, object]]) -> None:
    assert rfv["com_negativa"] == {
        "dias_desde_ultima_compra": 15,
        "n_dias_compra_3m": 2,
        "n_dias_compra_6m": 2,
        "n_dias_compra_12m": 2,
        "valor_compras_3m": Decimal("80.00"),
        "valor_compras_6m": Decimal("80.00"),
        "valor_compras_12m": Decimal("80.00"),
    }


def test_uma_linha_por_investidor_da_populacao(rfv: dict[str, dict[str, object]]) -> None:
    assert set(rfv) == {"fronteiras", "antigo", "com_negativa"}
