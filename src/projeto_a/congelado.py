"""Modelos congelados: só saem daqui se a avaliação registrada deles foi concluída."""

from pathlib import Path
from typing import Any, NamedTuple

from sklearn.base import BaseEstimator
from sklearn.calibration import CalibratedClassifierCV
from sqlalchemy import Connection

from projeto_a.avaliacao_teste import REGISTRO, carregar_modelos
from projeto_a.modelos import impressao
from projeto_a.publicacao import entrada_concluida
from projeto_a.variaveis import exigir_base_atual
from projeto_a.versoes import VersaoError


class Avaliado(NamedTuple):
    metadados: dict[str, Any]
    contexto: dict[str, Any]
    impressao: str
    modelos: dict[str, BaseEstimator]
    calibrado: CalibratedClassifierCV | None


def carregar_avaliado(conn: Connection, models_dir: Path, reports_dir: Path) -> Avaliado:
    """Modelos da última avaliação concluída, se a base e o código ainda são os dela.

    Só lê: o registro do teste nunca é gravado aqui.
    """
    metadados = exigir_base_atual(conn)
    contexto, salvo, _ = carregar_modelos(metadados, models_dir, reports_dir)
    identidade = impressao(contexto)
    if not entrada_concluida(reports_dir / REGISTRO, identidade):
        raise VersaoError(
            "Os modelos atuais não têm uma avaliação concluída no registro do teste: rode "
            "`python -m projeto_a avaliar-teste`."
        )
    return Avaliado(metadados, contexto, identidade, salvo["modelos"], salvo["calibrado"])
