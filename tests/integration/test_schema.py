import pytest
from sqlalchemy import Connection, bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.types import Text

from projeto_a.amostra import bucket
from projeto_a.db import executar_sql

pytestmark = pytest.mark.integration


def test_schema_e_idempotente_e_preserva_os_dados(conn: Connection) -> None:
    executar_sql(conn, "001_schema.sql")
    conn.execute(text("INSERT INTO metadados_pipeline VALUES ('carga', '{}')"))
    executar_sql(conn, "001_schema.sql")
    assert conn.scalar(text("SELECT count(*) FROM metadados_pipeline")) == 1
    assert set(
        conn.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()"))
    ) >= {
        "metadados_pipeline",
        "stg_operacoes",
        "stg_investidores",
        "operacoes",
        "investidores_bruto",
    }


def test_so_as_stagings_sao_unlogged(conn: Connection) -> None:
    consulta = "SELECT relname FROM pg_class WHERE relpersistence = 'u' AND relkind = 'r'"
    consulta += " AND relnamespace = current_schema()::regnamespace"
    assert set(conn.scalars(text(consulta))) == {"stg_operacoes", "stg_investidores"}


def test_bucket_sql_igual_ao_python(conn: Connection) -> None:
    codigos = ["3", "11", "6", "2317", *(str(10**9 + 7919 * i) for i in range(1000))]
    consulta = text("SELECT c, bucket_amostra(c) FROM unnest(:codigos) AS c").bindparams(
        bindparam("codigos", type_=ARRAY(Text))
    )
    no_banco = dict(conn.execute(consulta, {"codigos": codigos}).all())
    assert [no_banco[c] for c in codigos[:4]] == [45, 6, 1234, 9009]
    assert no_banco == {c: bucket(c) for c in codigos}
