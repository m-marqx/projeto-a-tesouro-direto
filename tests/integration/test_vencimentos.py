"""Valor a vencer (VAR-02), com valores calculados à mão."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Connection

from projeto_a import cortes
from projeto_a.cortes import CORTES, gravar_cortes, montar_cortes
from projeto_a.variaveis import criar_tabelas
from tests.fixtures.sintetico import Linha, investidor, operacao
from tests.integration.conftest import Preparar, linhas_do_corte

pytestmark = pytest.mark.integration

IPCA = "Tesouro IPCA+"
Valores = Callable[[list[Linha], date], dict[str, object]]


@pytest.fixture
def valores(conn: Connection, preparar_carga: Preparar) -> Valores:
    def _valores(operacoes: list[Linha], corte: date) -> dict[str, object]:
        preparar_carga(operacoes, [investidor(c) for c in {linha[0] for linha in operacoes}])
        gravar_cortes(conn)
        criar_tabelas(conn)
        linhas = linhas_do_corte(conn, "vencimentos", corte)
        return {codigo: linha["valor_a_vencer_6m"] for codigo, linha in linhas.items()}

    return _valores


def test_vencimento_entra_so_na_janela_do_alvo(valores: Valores) -> None:
    # Corte 2023-12-31, alvo até 2024-06-30.
    vencimentos = {
        "no_corte": "31/12/2023",
        "dia_seguinte": "01/01/2024",
        "fim_do_alvo": "30/06/2024",
        "depois": "01/07/2024",
    }
    operacoes = [
        operacao(codigo, "10/08/2023", IPCA, vencimento, valor_operacao="100,25")
        for codigo, vencimento in vencimentos.items()
    ]
    # Compra depois do corte de título que vence na janela.
    operacoes.append(operacao("depois", "01/01/2024", IPCA, "30/06/2024"))
    assert valores(operacoes, date(2023, 12, 31)) == {
        "no_corte": 0,
        "dia_seguinte": Decimal("100.25"),
        "fim_do_alvo": Decimal("100.25"),
        "depois": 0,
    }


@pytest.mark.parametrize(
    ("corte_teste", "indice", "vencimento"),
    [
        # m = 17: J_m do corte 2024-11-30 começa em 2023-07-01; a do 2025-05-31, em 2024-01-01.
        (date(2026, 5, 31), 1, "31/05/2025"),
        (date(2026, 5, 31), 2, "30/11/2025"),
        # m = 16: os mesmos inícios para os cortes 2024-10-31 e 2025-04-30.
        (date(2026, 4, 30), 1, "30/04/2025"),
        (date(2026, 4, 30), 2, "31/10/2025"),
    ],
)
def test_historico_comeca_no_mesmo_m_em_todos_os_cortes(
    valores: Valores,
    monkeypatch: pytest.MonkeyPatch,
    corte_teste: date,
    indice: int,
    vencimento: str,
) -> None:
    monkeypatch.setattr(cortes, "CORTES", montar_cortes(corte_teste))
    corte = cortes.CORTES[indice].data
    fora, dentro = {1: ("30/06/2023", "01/07/2023"), 2: ("31/12/2023", "01/01/2024")}[indice]
    operacoes = []
    for codigo, dia in (("fora", fora), ("dentro", dentro)):
        operacoes += [
            operacao(codigo, dia, IPCA, vencimento, valor_operacao="100,00"),
            # Compra recente de outro título, para estar na população.
            operacao(codigo, f"{corte:%d/%m/%Y}", "Tesouro Selic", "01/03/2029"),
        ]
    assert valores(operacoes, corte) == {"fora": 0, "dentro": 100}


def test_saidas_abatem_so_o_mesmo_titulo_com_piso_zero(valores: Valores) -> None:
    def op(tipo: str, valor: str, titulo: str = IPCA, vence: str = "15/03/2024") -> Linha:
        return operacao("a", "10/08/2023", titulo, vence, tipo=tipo, valor_operacao=valor)

    operacoes = [
        # 100 − 30 − 20 = 50; o depósito não conta.
        op("C", "100,00"),
        op("V", "30,00"),
        op("R", "20,00"),
        op("D", "500,00"),
        # Mesmo título com outro vencimento: 40 − 70 → 0, sem abater os 50.
        op("C", "40,00", vence="15/04/2024"),
        op("V", "70,00", vence="15/04/2024"),
        # Mesmo vencimento com outro título: 7.
        op("C", "7,00", titulo="Tesouro Prefixado"),
        # Mesmo vencimento e mesma família, outro título: 5 − 25 → 0, sem abater os 50.
        op("C", "5,00", titulo="Tesouro IPCA+ com Juros Semestrais"),
        op("V", "25,00", titulo="Tesouro IPCA+ com Juros Semestrais"),
    ]
    assert valores(operacoes, CORTES[0].data) == {"a": 57}
