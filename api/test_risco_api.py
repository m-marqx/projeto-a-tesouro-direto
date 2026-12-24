"""OPC-08 a OPC-11, com `risco_atual` sintética num schema temporário.

Sem DATABASE_URL os testes falham em vez de serem pulados.
"""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
import risco_api
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event, text

DDL = Path(__file__).parents[1] / "sql" / "310_risco_atual.sql"
URL_FALSA = "postgresql+psycopg://usuario_falso:senha_falsa@127.0.0.2:1/banco_falso"
SEM_RISCO = {"detail": "Nenhum risco para este código."}
INDISPONIVEL = {"detail": "Consulta de risco indisponível."}
LINHAS = [
    ("7", "2026-10-31", 0.125, 1, "impressao_a"),
    ("123456789012", "2026-11-30", 0.875, 10, "impressao_b"),
]


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    """O engine da própria API, com o schema trocado por um temporário."""
    schema = f"teste_api_{uuid4().hex}"
    monkeypatch.setattr(risco_api, "SCHEMA", schema)
    administrador = create_engine(os.environ["DATABASE_URL"])
    with administrador.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    engine = risco_api.criar_engine()
    try:
        yield engine
    finally:
        engine.dispose()
        with administrador.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        administrador.dispose()


@pytest.fixture
def cliente(engine: Engine) -> TestClient:
    with engine.begin() as conn:
        conn.execute(text(DDL.read_text(encoding="utf-8")))
        conn.execute(
            text("INSERT INTO risco_atual VALUES (:c, CAST(:d AS date), :p, :k, :i)"),
            [dict(zip("cdpki", linha, strict=True)) for linha in LINHAS],
        )
    return TestClient(risco_api.criar_app(engine))


@pytest.mark.parametrize("linha", LINHAS, ids=["um_digito", "doze_digitos"])
def test_codigo_presente_devolve_so_os_cinco_campos(cliente: TestClient, linha: tuple) -> None:
    resposta = cliente.get(f"/risco/{linha[0]}")
    assert resposta.status_code == 200
    campos = ("codigo", "corte", "probabilidade", "decil", "versao_modelo")
    assert resposta.json() == dict(zip(campos, linha, strict=True))


# Busca parcial não vale: "1" e "2" são pedaços de um código presente; "71" e "07" contêm outro.
@pytest.mark.parametrize("codigo", ["8", "07", "999999999999", "1", "2", "71"])
def test_codigo_ausente_tem_sempre_a_mesma_mensagem(cliente: TestClient, codigo: str) -> None:
    resposta = cliente.get(f"/risco/{codigo}")
    assert (resposta.status_code, resposta.json()) == (404, SEM_RISCO)


@pytest.mark.parametrize("codigo", ["abc", "1234567890123", "12a", "-1", "١٢٣", "7%0A"])
def test_formato_invalido_nao_chega_ao_banco(
    cliente: TestClient, engine: Engine, codigo: str
) -> None:
    conexoes = []
    event.listen(engine, "checkout", lambda *_: conexoes.append(1))
    assert cliente.get(f"/risco/{codigo}").status_code == 422
    assert conexoes == []
    # Prova de que o contador enxerga uma consulta.
    assert cliente.get("/risco/7").status_code == 200
    assert conexoes == [1]


def test_banco_fora_nao_expoe_a_conexao(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", URL_FALSA)
    resposta = TestClient(risco_api.criar_app()).get("/risco/7")
    assert (resposta.status_code, resposta.json()) == (503, INDISPONIVEL)
    tudo = f"{resposta.headers} {resposta.text}"
    for segredo in ("usuario_falso", "senha_falsa", "127.0.0.2", ":1/", "banco_falso"):
        assert segredo not in tudo


def test_sem_a_tabela_responde_503(engine: Engine) -> None:
    resposta = TestClient(risco_api.criar_app(engine)).get("/risco/7")
    assert (resposta.status_code, resposta.json()) == (503, INDISPONIVEL)


def test_conexao_padrao_usa_o_schema_mensal_e_desiste_em_3_segundos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Só monta o engine com uma URL falsa: o `mensal` real nunca é consultado."""
    monkeypatch.setenv("DATABASE_URL", URL_FALSA)
    engine = risco_api.criar_engine()
    pedidos = []

    @event.listens_for(engine, "do_connect")
    def anotar(_dialeto: object, _registro: object, _args: object, opcoes: dict) -> None:
        pedidos.append((opcoes["options"], opcoes["connect_timeout"]))

    TestClient(risco_api.criar_app(engine)).get("/risco/7")
    assert pedidos == [("-csearch_path=mensal", 3)]


def test_volta_a_responder_depois_que_o_banco_derruba_a_conexao(
    cliente: TestClient, engine: Engine
) -> None:
    assert cliente.get("/risco/7").status_code == 200
    with engine.connect() as conn:
        pid = conn.scalar(text("SELECT pg_backend_pid()"))
    fora = create_engine(os.environ["DATABASE_URL"])
    with fora.connect() as conn:
        # Espera até 5 s o servidor encerrar a conexão, que continua no pool.
        assert conn.scalar(text("SELECT pg_terminate_backend(:pid, 5000)"), {"pid": pid})
    fora.dispose()
    assert cliente.get("/risco/7").status_code == 200
