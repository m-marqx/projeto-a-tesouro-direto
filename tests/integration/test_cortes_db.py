"""Tabela `cortes` e cobertura exigida da carga (COR-03)."""

from dataclasses import astuple
from datetime import date

import pytest
from sqlalchemy import Connection, text

from projeto_a import cortes
from projeto_a.cortes import CORTES, CoberturaInsuficiente, gravar_cortes, montar_cortes
from projeto_a.db import CargaError
from projeto_a.versoes import VersaoError
from tests.integration.conftest import Preparar

pytestmark = pytest.mark.integration

RECUADO = montar_cortes(date(2026, 4, 30))


def tabela(conn: Connection) -> list[tuple[object, ...]]:
    return [tuple(linha) for linha in conn.execute(text("SELECT * FROM cortes ORDER BY corte"))]


def test_tabela_tem_as_datas_do_calendario_padrao(
    conn: Connection, preparar_carga: Preparar
) -> None:
    preparar_carga()
    gravar_cortes(conn)
    gravar_cortes(conn)  # repetir não duplica
    linhas = conn.execute(text("SELECT * FROM cortes ORDER BY corte")).mappings().all()
    assert dict(linhas[0]) == {
        "corte": date(2024, 5, 31),
        "papel": "treino",
        "inicio_3m": date(2024, 2, 29),
        "inicio_6m": date(2023, 11, 30),
        "inicio_12m": date(2023, 5, 31),
        "inicio_vencimentos": date(2022, 12, 31),
        "meses_historico_vencimentos": 17,
        "fim_alvo": date(2024, 11, 30),
    }
    assert tabela(conn) == [astuple(c) for c in CORTES]


def test_troca_de_calendario_revalida_a_cobertura_antes_de_escrever(
    conn: Connection, preparar_carga: Preparar, monkeypatch: pytest.MonkeyPatch
) -> None:
    preparar_carga(fim_cobertura="2026-10-31")
    monkeypatch.setattr(cortes, "CORTES", RECUADO)
    gravar_cortes(conn)
    conn.commit()
    assert [linha[6] for linha in tabela(conn)] == [16] * 5
    assert tabela(conn) == [astuple(c) for c in RECUADO]
    metadados = conn.execute(text("TABLE metadados_pipeline")).all()

    monkeypatch.setattr(cortes, "CORTES", CORTES)
    with pytest.raises(CoberturaInsuficiente) as erro:
        gravar_cortes(conn)
    assert "a 2026-10-31;" in str(erro.value)
    assert "a 2026-11-30." in str(erro.value)
    assert tabela(conn) == [astuple(c) for c in RECUADO]
    assert conn.execute(text("TABLE metadados_pipeline")).all() == metadados


@pytest.mark.parametrize(
    ("metadados", "citados"),
    [
        ({"fim_cobertura": "2026-11-29"}, ["2026-11-29", "2026-11-30"]),
        ({"inicio_cobertura": "2023-01-02"}, ["2023-01-02", "2023-01-01"]),
        # Nem J_12 do primeiro corte, que começa em 2023-06-01, está coberta.
        ({"inicio_cobertura": "2023-06-02"}, ["2023-06-02", "2023-01-01"]),
        ({"inicio_cobertura": None}, ["data ausente a 2026-11-30", "2023-01-01"]),
        ({"fim_cobertura": None}, ["2023-01-01 a data ausente", "2026-11-30"]),
    ],
)
def test_cobertura_curta_ou_ausente_para_sem_criar_a_tabela(
    conn: Connection,
    preparar_carga: Preparar,
    metadados: dict[str, str | None],
    citados: list[str],
) -> None:
    preparar_carga(**metadados)
    conn.execute(text("DROP TABLE IF EXISTS cortes"))
    with pytest.raises(CoberturaInsuficiente) as erro:
        gravar_cortes(conn)
    assert all(citado in str(erro.value) for citado in citados)
    assert conn.scalar(text("SELECT to_regclass('cortes')")) is None


def test_carga_ausente_ou_de_outra_versao_para(conn: Connection, preparar_carga: Preparar) -> None:
    with pytest.raises(CargaError, match="python -m projeto_a carregar"):
        gravar_cortes(conn)
    for versao in (None, "0" * 64):
        preparar_carga(versao_carga=versao)
        with pytest.raises(VersaoError, match="python -m projeto_a carregar"):
            gravar_cortes(conn)
