"""EXE-01: promoção do conjunto, desfeita por inteiro ou retomada depois de interrompida."""

import json
from pathlib import Path

import pytest

from projeto_a import config, publicacao
from projeto_a.__main__ import main
from projeto_a.avaliacao_teste import concluir_registro, gravar_registro, ler_registro
from projeto_a.publicacao import limpar, preparar, publicar, recuperar

IMPRESSAO = "a" * 64
METRICAS_CSV = (
    "modelo,metrica,valor,ic_inf,ic_sup,n_boot_validos\n"
    "recencia,pr_auc,0.700000,0.650000,0.750000,1000\n"
)
NOVOS = {
    "reports/figuras/cortes.png": "figura nova",
    "reports/figuras/km.png": "só existe na nova",
    "reports/metricas_teste.csv": METRICAS_CSV,
    "reports/tempos.csv": "só existe na nova",
    "models/modelos.joblib": "modelo novo",
}
ANTERIORES = {
    "reports/figuras/cortes.png": "figura anterior",
    "reports/metricas_teste.csv": "métricas anteriores",
    "reports/outro.csv": "não é gerado por all",
    "models/modelos.joblib": "modelo anterior",
}


class Queda(BaseException):
    """O processo morreu: nem os `except` de erros conhecidos a pegam."""


def conteudo(pasta: Path) -> dict[str, str]:
    return {
        a.relative_to(pasta).as_posix(): a.read_text(encoding="utf-8")
        for a in pasta.rglob("*")
        if a.is_file() and a.name != "teste_registro.json"
    }


def gravar(pasta: Path, arquivos: dict[str, str]) -> None:
    for nome, texto in arquivos.items():
        (pasta / nome).parent.mkdir(parents=True, exist_ok=True)
        (pasta / nome).write_text(texto, encoding="utf-8", newline="\n")


def entrada(completa: bool, impressao: str = IMPRESSAO) -> dict[str, object]:
    return {
        "impressao": impressao,
        "validacao_referencia": [],
        "metricas_referencia": [{"modelo": "recencia"}] if completa else None,
        "sha256_metricas": "d" * 64 if completa else None,
    }


@pytest.fixture(params=[False, True], ids=["pendente", "completa"])
def completa(request: pytest.FixtureRequest) -> bool:
    return request.param


@pytest.fixture
def pasta(tmp_path: Path, completa: bool) -> Path:
    """Um conjunto publicado e outro pronto em `.all/novo`."""
    gravar(tmp_path, ANTERIORES)
    gravar_registro(tmp_path / "reports/teste_registro.json", [entrada(completa)])
    preparar(tmp_path / "reports", tmp_path / "models")
    for nome, texto in NOVOS.items():
        raiz, resto = nome.split("/", 1)
        gravar(tmp_path / raiz / ".all/novo", {resto: texto})
    return tmp_path


def promover(pasta: Path) -> list[Path]:
    return publicar(pasta / "reports", pasta / "models", IMPRESSAO)


def cair_na_troca(monkeypatch: pytest.MonkeyPatch, indice: int, erro: BaseException) -> None:
    """Levanta `erro` na troca de número `indice`; as seguintes voltam a funcionar."""
    trocar = Path.replace
    chamadas = iter(range(100))

    def replace(origem: Path, destino: Path) -> Path:
        if next(chamadas) == indice:
            raise erro
        return trocar(origem, destino)

    monkeypatch.setattr(Path, "replace", replace)


# Três destinos já existem (duas trocas cada) e dois são novos (uma troca cada).
TROCAS = range(3 * 2 + 2)


def test_promove_o_conjunto_e_conclui_so_a_entrada_pendente(pasta: Path, completa: bool) -> None:
    registro = pasta / "reports/teste_registro.json"
    antes = registro.read_bytes()

    publicados = promover(pasta)
    limpar(pasta / "reports", pasta / "models")

    assert conteudo(pasta) == ANTERIORES | NOVOS
    assert sorted(p.relative_to(pasta).as_posix() for p in publicados) == sorted(NOVOS)
    assert not list(pasta.glob("*/.all"))
    if completa:
        assert registro.read_bytes() == antes
    else:
        [ultima] = ler_registro(registro)
        assert ultima["metricas_referencia"][0]["valor"] == 0.7
        assert len(ultima["sha256_metricas"]) == 64


@pytest.mark.parametrize("indice", TROCAS)
def test_falha_em_qualquer_troca_restaura_o_conjunto_anterior(
    pasta: Path, indice: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    registro = (pasta / "reports/teste_registro.json").read_bytes()
    cair_na_troca(monkeypatch, indice, PermissionError("arquivo aberto"))

    with pytest.raises(PermissionError, match="arquivo aberto"):
        promover(pasta)
    limpar(pasta / "reports", pasta / "models")

    assert conteudo(pasta) == ANTERIORES
    assert (pasta / "reports/teste_registro.json").read_bytes() == registro


@pytest.mark.parametrize("indice", TROCAS)
def test_queda_em_qualquer_troca_e_desfeita_na_execucao_seguinte(
    pasta: Path, indice: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    registro = (pasta / "reports/teste_registro.json").read_bytes()
    with monkeypatch.context() as queda:
        cair_na_troca(queda, indice, Queda())
        queda.setattr(publicacao, "recuperar", lambda reports_dir: None)
        with pytest.raises(Queda):
            promover(pasta)
    # A limpeza não pode levar as cópias antes de desfazer.
    limpar(pasta / "reports", pasta / "models")

    recuperar(pasta / "reports")
    limpar(pasta / "reports", pasta / "models")

    assert conteudo(pasta) == ANTERIORES
    assert (pasta / "reports/teste_registro.json").read_bytes() == registro


@pytest.mark.parametrize("indice", range(3))
def test_recuperacao_interrompida_pode_ser_repetida(
    pasta: Path, indice: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as queda:
        cair_na_troca(queda, len(TROCAS) - 1, Queda())
        queda.setattr(publicacao, "recuperar", lambda reports_dir: None)
        with pytest.raises(Queda):
            promover(pasta)
    with monkeypatch.context() as queda:
        cair_na_troca(queda, indice, Queda())
        with pytest.raises(Queda):
            recuperar(pasta / "reports")

    recuperar(pasta / "reports")
    limpar(pasta / "reports", pasta / "models")

    assert conteudo(pasta) == ANTERIORES


@pytest.mark.parametrize("completa", [False], indirect=True)
@pytest.mark.parametrize("concluiu", [False, True])
def test_queda_ao_concluir_o_registro_segue_o_estado_da_entrada(
    pasta: Path, concluiu: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Entrada concluída nunca é desfeita, e a publicação dela também não."""

    def concluir(*args: object) -> None:
        if concluiu:
            concluir_registro(*args)
        raise Queda

    with monkeypatch.context() as queda:
        queda.setattr(publicacao, "concluir_registro", concluir)
        queda.setattr(publicacao, "recuperar", lambda reports_dir: None)
        with pytest.raises(Queda):
            promover(pasta)
    registro = (pasta / "reports/teste_registro.json").read_bytes()

    recuperar(pasta / "reports")
    limpar(pasta / "reports", pasta / "models")

    assert conteudo(pasta) == (ANTERIORES | NOVOS if concluiu else ANTERIORES)
    assert (pasta / "reports/teste_registro.json").read_bytes() == registro
    assert bool(json.loads(registro)[0]["sha256_metricas"]) == concluiu


@pytest.mark.parametrize("completa", [True], indirect=True)
def test_registro_de_outra_avaliacao_desfaz_a_promocao(pasta: Path) -> None:
    registro = pasta / "reports/teste_registro.json"
    gravar_registro(registro, [entrada(True), entrada(True, "b" * 64)])
    antes = registro.read_bytes()

    with pytest.raises(Exception, match="não é desta avaliação"):
        promover(pasta)
    limpar(pasta / "reports", pasta / "models")

    assert conteudo(pasta) == ANTERIORES
    assert registro.read_bytes() == antes


def test_registro_nas_saidas_nao_substitui_o_persistente(pasta: Path) -> None:
    gravar(pasta / "reports/.all/novo", {"teste_registro.json": "[]"})
    assert pasta / "reports/teste_registro.json" not in promover(pasta)
    assert len(ler_registro(pasta / "reports/teste_registro.json")) == 1


def test_comando_seguinte_recupera_antes_de_rodar(
    pasta: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as queda:
        cair_na_troca(queda, 4, Queda())
        queda.setattr(publicacao, "recuperar", lambda reports_dir: None)
        with pytest.raises(Queda):
            promover(pasta)
    monkeypatch.setattr(config, "REPORTS_DIR", pasta / "reports")
    vistos = []
    monkeypatch.setattr(
        "projeto_a.__main__.gerar_todas",
        lambda reports: vistos.append((reports / "metricas_teste.csv").read_text("utf-8")) or [],
    )
    assert main(["figuras"]) == 0
    assert vistos == ["métricas anteriores"]


@pytest.mark.parametrize("texto", ["{", "[]", "[{}]", '["x"]'])
def test_lista_ilegivel_para_com_codigo_1_e_preserva_as_copias(
    pasta: Path, texto: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gravar(pasta / "reports/.all", {"promocao.json": texto, "anterior/x.csv": "cópia"})
    antes = conteudo(pasta)
    monkeypatch.setattr(config, "REPORTS_DIR", pasta / "reports")
    monkeypatch.setattr(config, "MODELS_DIR", pasta / "models")

    assert main(["all", "--sem-download"]) == 1

    assert "promocao.json está ilegível" in capsys.readouterr().err
    assert conteudo(pasta) == antes
