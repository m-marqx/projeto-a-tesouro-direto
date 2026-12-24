import subprocess
import sys

import psycopg
import pytest

from projeto_a.__main__ import ETAPAS, main
from projeto_a.config import RAIZ, ConfigError
from projeto_a.download import DownloadError, PortalError
from projeto_a.variaveis import LeakageError

COMANDOS = (
    "baixar",
    "carregar",
    "variaveis",
    "hipoteses",
    "treinar",
    "avaliar-teste",
    "figuras",
    "all",
    "sensibilidade",
    "atualizar",
)
ETAPAS_DO_ALL = (
    "baixar",
    "carregar",
    "variaveis",
    "hipoteses",
    "treinar",
    "avaliar-teste",
    "figuras",
)


def test_ajuda_lista_os_comandos() -> None:
    saida = subprocess.run(
        [sys.executable, "-m", "projeto_a", "--help"], capture_output=True, text=True, check=True
    ).stdout
    linhas = {linha.split()[0] for linha in saida.splitlines() if linha.strip()}
    assert set(COMANDOS) <= linhas


def test_makefile_chama_todos_os_comandos() -> None:
    primeira = (RAIZ / "Makefile").read_text(encoding="utf-8").splitlines()[0]
    assert set(primeira.removeprefix("COMANDOS := ").split()) == set(COMANDOS)


def test_all_continua_com_as_sete_etapas() -> None:
    assert ETAPAS == ETAPAS_DO_ALL


@pytest.mark.parametrize(
    "erro",
    [
        DownloadError("falhou"),
        PortalError("http://x", 500, "falhou"),
        ConfigError("falhou"),
        LeakageError("falhou"),
        OSError("falhou"),
        psycopg.OperationalError("falhou\nDETAIL: linha do investidor"),
    ],
    ids=lambda erro: type(erro).__name__,
)
def test_erro_conhecido_vira_uma_linha_e_codigo_1(
    erro: Exception, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def falhar(raw_dir: object) -> None:
        raise erro

    monkeypatch.setattr("projeto_a.__main__.baixar_bases", falhar)
    assert main(["baixar"]) == 1
    saida = capsys.readouterr().err
    assert "falhou" in saida
    assert "DETAIL" not in saida
