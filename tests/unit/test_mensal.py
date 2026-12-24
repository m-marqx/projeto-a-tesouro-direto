"""Corte mensal: funções puras (OPC-05)."""

from datetime import date

import pytest

from projeto_a.cortes import CORTES, Corte
from projeto_a.mensal import corte_mensal


@pytest.mark.parametrize(
    ("hoje", "corte"),
    [
        (date(2026, 12, 23), date(2026, 11, 30)),
        (date(2027, 1, 15), date(2026, 12, 31)),
        (date(2027, 2, 10), date(2027, 1, 31)),
        (date(2028, 3, 10), date(2028, 2, 29)),
        (date(2027, 1, 31), date(2026, 12, 31)),
        (date(2027, 2, 1), date(2027, 1, 31)),
    ],
    ids=str,
)
def test_corte_e_o_ultimo_dia_do_mes_anterior(hoje: date, corte: date) -> None:
    assert corte_mensal(hoje, 12).data == corte


@pytest.mark.parametrize(
    ("m", "inicio_vencimentos"), [(12, date(2025, 11, 30)), (17, date(2025, 6, 30))]
)
def test_janelas_do_corte_mensal(m: int, inicio_vencimentos: date) -> None:
    assert corte_mensal(date(2026, 12, 23), m) == Corte(
        data=date(2026, 11, 30),
        papel="teste",
        inicio_3m=date(2026, 8, 31),
        inicio_6m=date(2026, 5, 31),
        inicio_12m=date(2025, 11, 30),
        inicio_vencimentos=inicio_vencimentos,
        meses_historico_vencimentos=m,
        fim_alvo=date(2027, 5, 31),
    )


def test_corte_mensal_no_corte_de_teste_e_o_do_experimento() -> None:
    assert corte_mensal(date(2026, 1, 10), 12) == CORTES[-1]
