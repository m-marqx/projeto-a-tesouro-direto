import subprocess
import sys

import psycopg
import pytest

from projeto_a.__main__ import main
from projeto_a.config import ConfigError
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
)


def test_ajuda_lista_os_comandos() -> None:
    saida = subprocess.run(
        [sys.executable, "-m", "projeto_a", "--help"], capture_output=True, text=True, check=True
    ).stdout
    linhas = {linha.split()[0] for linha in saida.splitlines() if linha.strip()}
    assert set(COMANDOS) <= linhas


def test_comando_nao_implementado_sai_com_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["figuras"]) == 2
    assert "ainda não implementado" in capsys.readouterr().err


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
