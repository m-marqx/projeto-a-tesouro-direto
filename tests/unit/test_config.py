import os
import subprocess
import sys
from pathlib import Path

import pytest

from projeto_a import config
from projeto_a.download import API_URL

URL_FALSA = "postgresql+psycopg://u:s=1@localhost/falso"


@pytest.fixture(autouse=True)
def sem_configuracao_real(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(config, "RAIZ", tmp_path)


def test_url_do_ambiente_tem_precedencia(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("DATABASE_URL=postgresql://outro/banco\n", encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", URL_FALSA)
    assert config.get_database_url() == URL_FALSA


def test_url_do_arquivo_env(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        f'# DATABASE_URL=comentada\nOUTRA=1\nDATABASE_URL="{URL_FALSA}"\n', encoding="utf-8-sig"
    )
    assert config.get_database_url() == URL_FALSA


def test_url_ausente_levanta_config_error_com_instrucao() -> None:
    with pytest.raises(config.ConfigError, match=r"DATABASE_URL.*\.env\.example"):
        config.get_database_url()


def test_diretorios_sobrescritos_pelo_ambiente(tmp_path: Path) -> None:
    nomes = ("RAW_DIR", "REPORTS_DIR", "MODELS_DIR")
    ambiente = {f"PROJETO_A_{nome}": str(tmp_path / nome) for nome in nomes}
    codigo = f"from projeto_a import config\nfor n in {nomes}: print(getattr(config, n))"
    saida = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", codigo],
        env=os.environ | ambiente,
        capture_output=True,
        encoding="utf-8",
        check=True,
    ).stdout
    assert saida.splitlines() == [str(tmp_path / nome) for nome in nomes]


def test_constantes_do_projeto() -> None:
    assert (config.SEED, config.PCT_PADRAO, config.CODIGO_COMPRA) == (42, 10, "C")
    assert config.ANOS_OPERACOES == (2023, 2024, 2025, 2026)
    assert config.DATASET_CADASTRO == "48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741"
    assert config.DATASET_OPERACOES == "78739a33-4d2f-4e35-88fd-65f1ccbe81c4"
    assert API_URL == ("https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show")
