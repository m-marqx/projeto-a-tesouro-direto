import shutil
from pathlib import Path

import pytest

from projeto_a import versoes
from projeto_a.config import RAIZ


@pytest.fixture
def copia(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Cópia dos arquivos de versão do projeto, que o teste pode alterar."""
    for pasta in ("src", "sql"):
        shutil.copytree(RAIZ / pasta, tmp_path / pasta)
    for arquivo in (".python-version", "uv.lock", "README.md", "pyproject.toml"):
        shutil.copy(RAIZ / arquivo, tmp_path / arquivo)
    monkeypatch.setattr(versoes, "RAIZ", tmp_path)
    return tmp_path
