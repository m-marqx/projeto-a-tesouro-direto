from datetime import date

import pytest

from projeto_a.cortes import CORTES, CoberturaInsuficiente, fim_do_mes, montar_cortes


def test_cortes_seguem_a_tabela_de_ad_004() -> None:
    assert [(c.data, c.papel, c.inicio_12m, c.fim_alvo) for c in CORTES] == [
        (date(2023, 12, 31), "treino", date(2022, 12, 31), date(2024, 6, 30)),
        (date(2024, 6, 30), "treino", date(2023, 6, 30), date(2024, 12, 31)),
        (date(2024, 12, 31), "treino", date(2023, 12, 31), date(2025, 6, 30)),
        (date(2025, 6, 30), "validacao", date(2024, 6, 30), date(2025, 12, 31)),
        (date(2025, 12, 31), "teste", date(2024, 12, 31), date(2026, 6, 30)),
    ]


def test_janelas_de_3_e_6_meses_e_de_vencimentos_do_calendario_padrao() -> None:
    assert [
        (c.inicio_3m, c.inicio_6m, c.inicio_vencimentos, c.meses_historico_vencimentos)
        for c in CORTES
    ] == [
        (date(2023, 9, 30), date(2023, 6, 30), date(2022, 12, 31), 12),
        (date(2024, 3, 31), date(2023, 12, 31), date(2023, 6, 30), 12),
        (date(2024, 9, 30), date(2024, 6, 30), date(2023, 12, 31), 12),
        (date(2025, 3, 31), date(2024, 12, 31), date(2024, 6, 30), 12),
        (date(2025, 9, 30), date(2025, 6, 30), date(2024, 12, 31), 12),
    ]


def test_fim_do_mes() -> None:
    assert fim_do_mes(date(2024, 11, 30), 6) == date(2025, 5, 31)
    assert fim_do_mes(date(2024, 5, 31), -3) == date(2024, 2, 29)
    assert fim_do_mes(date(2025, 5, 31), -17) == date(2023, 12, 31)


def test_corte_de_teste_em_abril_recua_todos_os_cortes_um_mes() -> None:
    teste = montar_cortes(date(2026, 4, 30))
    assert [(c.data, c.papel, c.inicio_12m, c.fim_alvo) for c in teste] == [
        (date(2024, 4, 30), "treino", date(2023, 4, 30), date(2024, 10, 31)),
        (date(2024, 10, 31), "treino", date(2023, 10, 31), date(2025, 4, 30)),
        (date(2025, 4, 30), "treino", date(2024, 4, 30), date(2025, 10, 31)),
        (date(2025, 10, 31), "validacao", date(2024, 10, 31), date(2026, 4, 30)),
        (date(2026, 4, 30), "teste", date(2025, 4, 30), date(2026, 10, 31)),
    ]
    assert [c.meses_historico_vencimentos for c in teste] == [16] * 5
    assert teste[0].inicio_vencimentos == date(2022, 12, 31)


@pytest.mark.parametrize(
    ("inicio_cobertura", "meses"),
    [
        (date(2022, 1, 1), 17),
        (date(2023, 1, 1), 17),
        (date(2023, 1, 2), 16),
        (date(2023, 6, 1), 12),
    ],
)
def test_historico_de_vencimentos_e_o_maior_coberto(inicio_cobertura: date, meses: int) -> None:
    cortes = montar_cortes(date(2026, 5, 31), inicio_cobertura=inicio_cobertura)
    assert [c.meses_historico_vencimentos for c in cortes] == [meses] * 5


def test_sem_12_meses_completos_no_primeiro_corte_cita_as_duas_datas() -> None:
    with pytest.raises(CoberturaInsuficiente) as erro:
        montar_cortes(date(2026, 5, 31), inicio_cobertura=date(2023, 6, 2))
    assert "desde 2023-06-01" in str(erro.value)
    assert "começa em 2023-06-02" in str(erro.value)
