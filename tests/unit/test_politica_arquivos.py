"""INF-04: nenhum dado, arquivo bruto ou modelo treinado entra no git (AD-008)."""

import subprocess
from pathlib import Path

RAIZ = Path(__file__).parents[2]


def arquivos_proibidos(repo: Path) -> list[str]:
    saida = subprocess.run(
        ["git", "ls-files", "-z"], cwd=repo, capture_output=True, check=True
    ).stdout.decode("utf-8")
    return [
        nome
        for nome in saida.split("\0")
        if nome.lower().startswith(("data/", "models/"))
        or nome.lower().endswith((".zip", ".gz", ".parquet"))
    ]


def test_repositorio_nao_versiona_dados() -> None:
    assert arquivos_proibidos(RAIZ) == []


def test_arquivos_proibidos_sao_listados(tmp_path: Path) -> None:
    proibidos = ["a.zip", "data/x.csv", "models/m.json", "sub/B.GZ", "sub/c.parquet"]
    for nome in [*proibidos, "src/data.py"]:
        (tmp_path / nome).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nome).touch()
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-f", "."], cwd=tmp_path, check=True)

    assert sorted(arquivos_proibidos(tmp_path)) == proibidos
