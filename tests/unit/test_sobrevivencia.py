import math

import pandas as pd
import pytest

from projeto_a.sobrevivencia import agrupar_raros, logrank, tabela_km


def coorte(duracoes: list[int], eventos: list[int], grupos: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"duracao_dias": duracoes, "evento": eventos, "grupo": grupos})


def test_curva_de_4_investidores_calculada_a_mao() -> None:
    linhas = tabela_km(coorte([3, 5, 8, 9], [1, 1, 1, 1], ["selic"] * 4), tempos=(4,))
    assert linhas.to_dict("records") == [
        {
            "grupo": "selic",
            "n_investidores": 4,
            "tempo_dias": 4,
            "sobrevivencia": pytest.approx(0.75),
            "ic_inferior": pytest.approx(0.1279, abs=5e-5),
            "ic_superior": pytest.approx(0.9605, abs=5e-5),
            "em_risco": 3,
        }
    ]


def test_tempos_padrao_por_grupo_com_censura() -> None:
    # `ipca`: evento em 30, censura em 90, evento em 200 com um só em risco.
    dados = coorte([30, 90, 200, 400, 400], [1, 0, 1, 0, 0], ["ipca"] * 3 + ["selic"] * 2)
    linhas = tabela_km(dados)
    assert list(zip(linhas["grupo"], linhas["tempo_dias"], strict=True)) == [
        (grupo, t) for grupo in ("ipca", "selic") for t in (30, 90, 180, 365)
    ]
    assert linhas["n_investidores"].tolist() == [3] * 4 + [2] * 4
    assert linhas["em_risco"].tolist() == [3, 2, 1, 0, 2, 2, 2, 2]
    assert linhas["sobrevivencia"].tolist() == pytest.approx([2 / 3] * 3 + [0] + [1] * 4)


def test_logrank_do_exemplo_do_lifelines() -> None:
    dados = coorte(
        [5, 3, 9, 8, 7, 4, 4, 3, 2, 5, 6, 7],
        [1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 0],
        ["a"] * 4 + ["b"] * 5 + ["c"] * 3,
    )
    assert logrank(dados) == {
        "estatistica": pytest.approx(1.0800, abs=5e-5),
        "graus_liberdade": 2,
        "p_valor": pytest.approx(0.5827, abs=5e-5),
    }


def test_agrupar_raros_junta_grupos_com_menos_de_100() -> None:
    grupos = pd.Series(["selic"] * 100 + ["ipca"] * 99 + ["ntnb1"] * 2)
    agrupados = agrupar_raros(grupos)
    assert agrupados.tolist() == ["selic"] * 100 + ["outros"] * 101
    dados = pd.DataFrame({"duracao_dias": 40, "evento": 1, "grupo": agrupados})
    assert sorted(tabela_km(dados)["grupo"].unique()) == ["outros", "selic"]


@pytest.mark.parametrize("n_linhas", [0, 3])
def test_logrank_com_menos_de_dois_grupos_da_nan(n_linhas: int) -> None:
    dados = coorte([3, 5, 8][:n_linhas], [1, 0, 1][:n_linhas], ["selic"] * n_linhas)
    resultado = logrank(dados)
    assert set(resultado) == {"estatistica", "graus_liberdade", "p_valor"}
    assert all(math.isnan(valor) for valor in resultado.values())


def test_tabela_sem_investidores_fica_vazia_com_as_colunas() -> None:
    linhas = tabela_km(coorte([], [], []))
    assert linhas.empty
    assert "sobrevivencia" in linhas.columns
