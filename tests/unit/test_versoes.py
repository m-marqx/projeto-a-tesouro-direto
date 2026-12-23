from pathlib import Path

import pytest

from projeto_a.versoes import VersaoError, exigir_versao, versao_etapa


def acrescentar(arquivo: Path, texto: str = "\n-- alterado\n") -> None:
    with arquivo.open("ab") as saida:
        saida.write(texto.encode())


@pytest.mark.parametrize(
    "arquivo",
    [
        "src/projeto_a/config.py",
        "src/projeto_a/amostra.py",
        "src/projeto_a/db.py",
        "src/projeto_a/carga.py",
        "src/projeto_a/qualidade.py",
        "src/projeto_a/versoes.py",
        "src/projeto_a/privacidade.py",
        "sql/001_schema.sql",
        "sql/010_tipar_operacoes.sql",
        "sql/036_selic_preco_zero.sql",
        "sql/099_novo.sql",
        ".python-version",
        "uv.lock",
    ],
)
def test_arquivo_de_calculo_muda_a_versao_da_carga(copia: Path, arquivo: str) -> None:
    antes = versao_etapa("carga")
    acrescentar(copia / arquivo)
    assert versao_etapa("carga") != antes


@pytest.mark.parametrize(
    "arquivo",
    [
        "README.md",
        "pyproject.toml",
        "src/projeto_a/__main__.py",
        "src/projeto_a/download.py",
        "sql/100_cortes.sql",
    ],
)
def test_arquivo_de_fora_do_calculo_mantem_a_versao_da_carga(copia: Path, arquivo: str) -> None:
    antes = versao_etapa("carga")
    acrescentar(copia / arquivo)
    assert versao_etapa("carga") == antes


def test_fim_de_linha_nao_muda_a_versao(copia: Path) -> None:
    versoes_por_fim = []
    for fim in (b"\n", b"\r\n"):
        for arquivo in [*copia.rglob("*.py"), *copia.rglob("*.sql"), copia / "uv.lock"]:
            conteudo = arquivo.read_bytes().replace(b"\r\n", b"\n")
            arquivo.write_bytes(conteudo.replace(b"\n", fim))
        versoes_por_fim.append(versao_etapa("carga"))
    assert versoes_por_fim[0] == versoes_por_fim[1]


def test_renomear_um_sql_muda_a_versao(copia: Path) -> None:
    antes = versao_etapa("carga")
    (copia / "sql/036_selic_preco_zero.sql").rename(copia / "sql/037_selic_preco_zero.sql")
    assert versao_etapa("carga") != antes


def test_exigir_versao_recusa_ausente_ou_divergente(copia: Path) -> None:
    exigir_versao("carga", versao_etapa("carga"))
    for registrada in (None, "0" * 64):
        with pytest.raises(VersaoError, match="python -m projeto_a carregar"):
            exigir_versao("carga", registrada)


@pytest.mark.parametrize(
    "arquivo",
    [
        "src/projeto_a/cortes.py",
        "src/projeto_a/variaveis.py",
        "sql/100_cortes.sql",
        "sql/110_populacao_alvo.sql",
        "sql/140_auditoria.sql",
    ],
)
def test_arquivo_de_calculo_muda_a_versao_da_base(copia: Path, arquivo: str) -> None:
    antes = versao_etapa("base")
    acrescentar(copia / arquivo)
    assert versao_etapa("base") != antes


@pytest.mark.parametrize(
    "arquivo",
    [
        "src/projeto_a/hipoteses.py",
        "sql/036_selic_preco_zero.sql",
        "sql/150_canal_predominante.sql",
    ],
)
def test_arquivo_de_fora_do_calculo_mantem_a_versao_da_base(copia: Path, arquivo: str) -> None:
    antes = versao_etapa("base")
    acrescentar(copia / arquivo)
    assert versao_etapa("base") == antes
