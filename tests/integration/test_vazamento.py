"""Invariância por truncamento: nenhuma variável de um corte lê o que veio depois dele (RNF03)."""

import pandas as pd
import pytest
from sqlalchemy import Connection, text

from projeto_a.cortes import CORTES, Corte
from projeto_a.variaveis import FEATURES, construir, ler_base
from tests.fixtures.sintetico import cenario_vazamento
from tests.integration.conftest import Preparar

pytestmark = pytest.mark.integration


def base_do_corte(conn: Connection, corte: Corte) -> pd.DataFrame:
    construir(conn)
    base = ler_base(conn, [corte.papel])
    return base[base["corte"] == corte.data].set_index("codigo_investidor")


@pytest.mark.parametrize("corte", CORTES, ids=lambda corte: str(corte.data))
def test_apagar_o_futuro_so_muda_o_alvo(
    conn: Connection, preparar_carga: Preparar, corte: Corte
) -> None:
    preparar_carga(*cenario_vazamento((c.data, c.fim_alvo) for c in CORTES))
    completa = base_do_corte(conn, corte)
    assert {"ativo", "vendedor", f"novo{CORTES.index(corte)}"} <= set(completa.index)

    entidades = conn.execute(text("SELECT count(*) FROM entidades")).scalar_one()
    for tabela, coluna in (("operacoes", "data_operacao"), ("investidores", "data_adesao")):
        apagadas = conn.execute(
            text(f"DELETE FROM {tabela} WHERE {coluna} > :corte"), {"corte": corte.data}
        ).rowcount
        assert apagadas > 0
    conn.commit()
    truncada = base_do_corte(conn, corte)
    assert conn.execute(text("SELECT count(*) FROM entidades")).scalar_one() == entidades

    # NaN e None contam como iguais; linhas a mais ou a menos falham.
    pd.testing.assert_frame_equal(
        completa[list(FEATURES)], truncada[list(FEATURES)], check_exact=True
    )
    # Controle positivo: sem o futuro ninguém volta a comprar, então o teste enxerga o futuro.
    assert (completa.loc[["ativo", "vendedor"], "alvo"] == 0).all()
    assert (truncada["alvo"] == 1).all()
