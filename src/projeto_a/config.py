"""Constantes e caminhos do projeto."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

DATASET_CADASTRO = "48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741"
DATASET_OPERACOES = "78739a33-4d2f-4e35-88fd-65f1ccbe81c4"
ANOS_OPERACOES = (2023, 2024, 2025, 2026)

SEED = 42
SAL_AMOSTRA = "projeto-a"
PCT_PADRAO = 10
CODIGO_COMPRA = "C"  # AD-005; conferido a cada carga pela QUA-01

RAW_DIR = Path(os.environ.get("PROJETO_A_RAW_DIR") or RAIZ / "data" / "raw")
REPORTS_DIR = Path(os.environ.get("PROJETO_A_REPORTS_DIR") or RAIZ / "reports")
MODELS_DIR = Path(os.environ.get("PROJETO_A_MODELS_DIR") or RAIZ / "models")


class ConfigError(Exception):
    """Configuração ausente ou inválida."""


def get_database_url() -> str:
    """Lê DATABASE_URL do ambiente ou, na falta dele, do arquivo .env na raiz."""
    url = os.environ.get("DATABASE_URL", "")
    arquivo = RAIZ / ".env"
    if not url and arquivo.is_file():
        for linha in arquivo.read_text(encoding="utf-8-sig").splitlines():
            chave, _, valor = linha.partition("=")
            if chave.strip() == "DATABASE_URL":
                url = valor.strip().strip("\"'")
    if not url:
        raise ConfigError("DATABASE_URL não definida: copie .env.example para .env e preencha.")
    return url
