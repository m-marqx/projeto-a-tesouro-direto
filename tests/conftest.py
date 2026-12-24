import shutil
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest

from projeto_a import config, mensal, versoes
from projeto_a.config import RAIZ


@pytest.fixture(scope="session", autouse=True)
def saidas_isoladas(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Nenhum teste alcança os `data/raw`, `reports/` e `models/` reais, nem por subprocesso.

    Em especial, o registro do teste único em `reports/teste_registro.json`. O schema `mensal`
    real também fica fora do alcance, mas só neste processo.
    """
    with pytest.MonkeyPatch.context() as sessao:
        for nome in ("RAW_DIR", "REPORTS_DIR", "MODELS_DIR"):
            pasta = tmp_path_factory.mktemp(nome.lower())
            sessao.setattr(config, nome, pasta)
            sessao.setenv(f"PROJETO_A_{nome}", str(pasta))
        sessao.setattr(mensal, "SCHEMA", f"teste_mensal_{uuid4().hex}")
        yield


@pytest.fixture
def copia(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Cópia dos arquivos de versão do projeto, que o teste pode alterar."""
    for pasta in ("src", "sql"):
        shutil.copytree(RAIZ / pasta, tmp_path / pasta)
    for arquivo in (".python-version", "uv.lock", "README.md", "pyproject.toml"):
        shutil.copy(RAIZ / arquivo, tmp_path / arquivo)
    monkeypatch.setattr(versoes, "RAIZ", tmp_path)
    return tmp_path
