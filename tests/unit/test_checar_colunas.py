import pytest

from projeto_a.variaveis import CATEGORICAS, FEATURES, LeakageError, checar_colunas


def test_features_sao_as_21_colunas_da_spec() -> None:
    assert FEATURES == (
        "dias_desde_ultima_compra",
        *("n_dias_compra_3m", "n_dias_compra_6m", "n_dias_compra_12m"),
        *("valor_compras_3m", "valor_compras_6m", "valor_compras_12m"),
        "n_tipos_titulo_12m",
        *("part_selic_12m", "part_prefixado_12m", "part_ipca_12m", "part_ntnb1_12m"),
        "part_outros_12m",
        *("n_dias_saida_12m", "valor_saidas_12m", "prop_homebroker_12m", "valor_a_vencer_6m"),
        *("dias_desde_adesao", "n_instituicoes", "uf", "profissao"),
    )
    assert len(FEATURES) == 21
    assert CATEGORICAS == ("uf", "profissao")


@pytest.mark.parametrize(
    "coluna",
    [
        "situacao_conta",
        "operou_12m",
        "idade",
        "genero",
        "estado_civil",
        "cidade",
        "pais",
        "faixa_etaria",
        "regiao",
        "alvo",
    ],
)
def test_coluna_proibida_levanta_leakage_error(coluna: str) -> None:
    with pytest.raises(LeakageError, match=coluna):
        checar_colunas([*FEATURES, coluna])


def test_features_passam() -> None:
    checar_colunas(FEATURES)
