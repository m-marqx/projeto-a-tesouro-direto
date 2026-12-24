"""Modelos congelados: só com a avaliação concluída, e sem nunca gravar no registro (OPC-01)."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from projeto_a import config
from projeto_a.congelado import Avaliado, carregar_avaliado
from projeto_a.modelos import Recencia
from projeto_a.versoes import VersaoError
from tests.integration.conftest import foto, manifesto

pytestmark = pytest.mark.integration

REGISTRO = "reports/teste_registro.json"


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


def carregar(engine: Engine) -> Avaliado:
    with engine.connect() as conn:
        return carregar_avaliado(conn, config.MODELS_DIR, config.REPORTS_DIR)


def editar_registro(pasta: Path, **campos: object) -> None:
    registro = json.loads((pasta / REGISTRO).read_text(encoding="utf-8"))
    registro[-1] |= campos
    (pasta / REGISTRO).write_text(json.dumps(registro), encoding="utf-8")


def test_avaliacao_concluida_devolve_os_modelos_e_a_identidade(
    engine: Engine, saida_avaliada: Path, metadados: dict[str, dict]
) -> None:
    antes = foto(saida_avaliada)
    avaliado = carregar(engine)

    gravado = manifesto(saida_avaliada)
    assert avaliado.metadados == metadados["base"]
    assert avaliado.contexto == gravado["contexto"]
    assert avaliado.impressao == gravado["impressao"]
    assert list(avaliado.modelos) == list(gravado["contexto"]["modelos"])
    assert isinstance(avaliado.modelos["recencia"], Recencia)
    assert avaliado.modelos["recencia"].isotonica_ is not None
    escolhido = gravado["contexto"]["modelos"][gravado["contexto"]["escolhido"]]
    assert (avaliado.calibrado is None) == (escolhido["calibrador"] is None)
    assert foto(saida_avaliada) == antes


@pytest.mark.parametrize(
    "estragar",
    [
        lambda pasta: (pasta / REGISTRO).unlink(),
        lambda pasta: editar_registro(pasta, sha256_metricas="", metricas_referencia=None),
        lambda pasta: editar_registro(pasta, impressao="0" * 64),
    ],
    ids=["ausente", "sem_sha256", "outra_impressao"],
)
def test_sem_avaliacao_concluida_recusa_e_nao_toca_no_registro(
    engine: Engine, saida_avaliada: Path, estragar: Callable[[Path], object]
) -> None:
    estragar(saida_avaliada)
    antes = foto(saida_avaliada)
    with pytest.raises(VersaoError, match="avaliar-teste"):
        carregar(engine)
    assert foto(saida_avaliada) == antes


@pytest.mark.parametrize(
    ("etapa", "campo", "refazer"),
    [("carga", "versao_carga", "carregar"), ("base", "versao_base", "variaveis")],
)
def test_base_de_outra_versao_pede_a_etapa_a_refazer(
    engine: Engine,
    saida_avaliada: Path,
    metadados: dict[str, dict],
    etapa: str,
    campo: str,
    refazer: str,
) -> None:
    antes = foto(saida_avaliada)
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE metadados_pipeline SET conteudo = conteudo || CAST(:novo AS jsonb)"
                " WHERE etapa = :etapa"
            ),
            {"novo": json.dumps({campo: "0" * 64}), "etapa": etapa},
        )
    with pytest.raises(VersaoError, match=f"python -m projeto_a {refazer}`"):
        carregar(engine)
    assert foto(saida_avaliada) == antes


def test_modelos_de_outra_versao_pedem_treinar(engine: Engine, saida_avaliada: Path) -> None:
    caminho = saida_avaliada / "models/manifest_modelos.json"
    gravado = manifesto(saida_avaliada)
    gravado["contexto"]["pipeline"]["versao_modelagem"] = "0" * 64
    caminho.write_text(json.dumps(gravado), encoding="utf-8")
    antes = foto(saida_avaliada)
    with pytest.raises(VersaoError, match="python -m projeto_a treinar`"):
        carregar(engine)
    assert foto(saida_avaliada) == antes
