"""Consulta local do risco de um investidor, lido da tabela que `atualizar` publica."""

import os
from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

SCHEMA = "mensal"
CONSULTA = text(
    "SELECT codigo_investidor AS codigo, corte, probabilidade, decil, impressao AS versao_modelo "
    "FROM risco_atual WHERE codigo_investidor = :codigo"
)


class Risco(BaseModel):
    codigo: str
    corte: date
    probabilidade: float
    decil: int  # 10 = maior risco
    versao_modelo: str


def criar_engine() -> Engine:
    return create_engine(
        os.environ["DATABASE_URL"],
        connect_args={"options": f"-csearch_path={SCHEMA}", "connect_timeout": 3},
        pool_pre_ping=True,
    )


def criar_app(engine: Engine | None = None) -> FastAPI:
    engine = engine or criar_engine()
    app = FastAPI(title="Risco de abandono")

    @app.get("/risco/{codigo}")
    def risco(codigo: Annotated[str, Path(pattern="^[0-9]{1,12}$")]) -> Risco:
        try:
            with engine.connect() as conn:
                linha = conn.execute(CONSULTA, {"codigo": codigo}).mappings().one_or_none()
        except SQLAlchemyError:
            # O texto do erro traz host, porta e usuário da conexão.
            raise HTTPException(503, "Consulta de risco indisponível.") from None
        if linha is None:
            # A mesma mensagem sempre: não revela se o código existe na base completa.
            raise HTTPException(404, "Nenhum risco para este código.")
        return Risco(**linha)

    return app
