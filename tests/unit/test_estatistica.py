import math

import pytest

from projeto_a.estatistica import two_proportion_test

CHAVES = {"p1", "p2", "diff_pp", "ci_low_pp", "ci_high_pp", "z", "p_value", "cohen_h"}


def test_caso_conhecido_da_spec() -> None:
    assert two_proportion_test(30, 100, 20, 100) == pytest.approx(
        {
            "p1": 0.30,
            "p2": 0.20,
            "diff_pp": 10.0,
            "ci_low_pp": -1.9220,
            "ci_high_pp": 21.9220,
            "z": 1.6330,
            "p_value": 0.1025,
            "cohen_h": 0.2320,
        },
        rel=0,
        abs=5e-5,
    )


def test_diferenca_negativa_inverte_o_sinal_e_mantem_o_p() -> None:
    resultado = two_proportion_test(20, 100, 30, 100)
    assert resultado["diff_pp"] == pytest.approx(-10.0)
    assert resultado["z"] == pytest.approx(-1.6330, abs=5e-5)
    assert resultado["cohen_h"] == pytest.approx(-0.2320, abs=5e-5)
    assert resultado["p_value"] == pytest.approx(0.1025, abs=5e-5)


@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2"), [(20, 100, 40, 200), (0, 100, 0, 50), (100, 100, 50, 50)]
)
def test_proporcoes_iguais_dao_z_0_e_p_1(x1: int, n1: int, x2: int, n2: int) -> None:
    resultado = two_proportion_test(x1, n1, x2, n2)
    assert (resultado["z"], resultado["p_value"], resultado["diff_pp"]) == (0, 1, 0)


@pytest.mark.parametrize(("n1", "n2"), [(0, 100), (100, 0), (0, 0)])
def test_grupo_vazio_da_nan(n1: int, n2: int) -> None:
    resultado = two_proportion_test(0, n1, 0, n2)
    assert set(resultado) == CHAVES
    assert all(math.isnan(valor) for valor in resultado.values())
