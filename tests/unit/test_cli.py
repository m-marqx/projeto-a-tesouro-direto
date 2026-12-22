import subprocess
import sys

import pytest

from projeto_a.__main__ import main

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
    assert main(["treinar"]) == 2
    assert "ainda não implementado" in capsys.readouterr().err
