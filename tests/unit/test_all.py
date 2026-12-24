"""EXE-01 a EXE-03: ordem, isolamento, tempos, manifesto e registro do comando `all`."""

import csv
import json
from contextlib import nullcontext
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from projeto_a import config
from projeto_a.__main__ import main
from projeto_a.avaliacao_teste import gravar_registro, ler_registro, verificar_registro
from projeto_a.db import CargaError
from projeto_a.download import ItemManifest, gravar_manifest
from tests.unit.test_publicacao import METRICAS_CSV

ETAPAS = [
    "baixar",
    "carregar",
    "variaveis",
    "hipoteses",
    "treinar",
    "avaliar-teste",
    "figuras",
]
ITENS = [
    ItemManifest("cadastro", "id-1", "Investidores até 2017", "http://x/a.zip", 1, None, "a" * 64),
    ItemManifest("operações", "id-2", "Operações de 2023", "http://x/b.zip", 2, "2026", "b" * 64),
]
PUBLICADOS = {
    "models/manifest_modelos.json",
    "models/modelos.joblib",
    "reports/figuras/cortes.png",
    "reports/km_sobrevivencia.csv",
    "reports/manifest_dados.json",
    "reports/metricas_teste.csv",
    "reports/populacao_cortes.csv",
    "reports/qualidade_carga.csv",
    "reports/tempos.csv",
    "reports/teste_registro.json",
    "reports/validacao.csv",
}


class Pipeline:
    """Etapas falsas que gravam onde mandam. `lote` muda o conteúdo e a impressão."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz
        self.lote = "a"
        self.falha: str | None = None
        self.rodadas: list[str] = []
        self.destinos: list[Path] = []
        self.novas: list[bool] = []
        self.pct: list[int] = []

    def _etapa(self, nome: str, *caminhos: Path) -> None:
        self.rodadas.append(nome)
        self.destinos += [caminho.parent for caminho in caminhos]
        for caminho in caminhos:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(f"{nome} do lote {self.lote}", encoding="utf-8")
        # Depois de gravar: a saída parcial não pode aparecer entre as publicadas.
        if self.falha == nome:
            raise CargaError(f"falhou em {nome}")

    def baixar(self, raw_dir: Path) -> Path:
        assert raw_dir == self.raiz / "raw"
        self._etapa("baixar")
        return raw_dir / "manifest.json"

    def carregar(self, pct: int) -> Path:
        self.pct.append(pct)
        self._etapa("carregar", config.REPORTS_DIR / "qualidade_carga.csv")
        # O portal publica outro lote enquanto o pipeline ainda usa este.
        gravar_manifest([], self.raiz / "raw/manifest.json")
        return config.REPORTS_DIR / "qualidade_carga.csv"

    def gravar_populacao(self, conn: object, caminho: Path) -> None:
        self._etapa("variaveis", caminho)

    def hipoteses(self, conn: object, reports: Path) -> list[Path]:
        self._etapa("hipoteses", reports / "km_sobrevivencia.csv")
        return []

    def treinar(self, conn: object, models: Path, reports: Path) -> list[Path]:
        self._etapa("treinar", models / "modelos.joblib", reports / "validacao.csv")
        manifesto = json.dumps({"impressao": self.lote * 64})
        (models / "manifest_modelos.json").write_text(manifesto, encoding="utf-8")
        return []

    def avaliar(
        self,
        conn: object,
        models: Path,
        reports: Path,
        nova: bool,
        registro_path: Path,
        adiar_conclusao: bool,
    ) -> list[Path]:
        assert registro_path == self.raiz / "reports/teste_registro.json"
        assert adiar_conclusao is True
        self.novas.append(nova)
        registro = ler_registro(registro_path)
        impressao = self.lote * 64
        if verificar_registro(registro, impressao, nova) != "repetida":
            entrada = {"impressao": impressao, "validacao_referencia": []}
            registro.append(entrada | {"metricas_referencia": None, "sha256_metricas": None})
            gravar_registro(registro_path, registro)
        self._etapa("avaliar-teste", reports / "metricas_teste.csv")
        (reports / "metricas_teste.csv").write_text(METRICAS_CSV, encoding="utf-8")
        return []

    def figuras(self, reports: Path) -> list[Path]:
        # As figuras leem os relatórios desta execução, não os publicados.
        assert (reports / "metricas_teste.csv").read_text(encoding="utf-8") == METRICAS_CSV
        self._etapa("figuras", reports / "figuras/cortes.png")
        return []

    def foto(self) -> dict[str, bytes]:
        return {
            a.relative_to(self.raiz).as_posix(): a.read_bytes()
            for sub in ("reports", "models")
            for a in (self.raiz / sub).rglob("*")
            if a.is_file()
        }

    def registro(self) -> list[tuple[str, bool]]:
        """Lote e situação de cada entrada."""
        entradas = ler_registro(self.raiz / "reports/teste_registro.json")
        return [(e["impressao"][0], bool(e["sha256_metricas"])) for e in entradas]


@pytest.fixture
def pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Pipeline:
    """Nenhuma etapa real pode rodar: todas as funções e a conexão são trocadas."""
    falso = Pipeline(tmp_path)
    (tmp_path / "raw").mkdir()
    for nome, sub in (("RAW_DIR", "raw"), ("REPORTS_DIR", "reports"), ("MODELS_DIR", "models")):
        monkeypatch.setattr(config, nome, tmp_path / sub)
    base = {"carga": {"manifesto": [asdict(item) for item in ITENS]}}
    for nome, funcao in {
        "criar_engine": lambda: SimpleNamespace(connect=nullcontext),
        "baixar_bases": falso.baixar,
        "carregar": falso.carregar,
        "construir": lambda conn: None,
        "gravar_populacao": falso.gravar_populacao,
        "rodar": falso.hipoteses,
        "rodar_treino": falso.treinar,
        "rodar_avaliacao": falso.avaliar,
        "gerar_todas": falso.figuras,
        "exigir_base_atual": lambda conn: base,
    }.items():
        monkeypatch.setattr(f"projeto_a.__main__.{nome}", funcao)
    return falso


def ler_tempos(pipeline: Pipeline) -> list[dict[str, str]]:
    with (pipeline.raiz / "reports/tempos.csv").open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def test_roda_as_sete_etapas_em_ordem_e_publica_o_conjunto(pipeline: Pipeline) -> None:
    assert main(["all"]) == 0

    assert pipeline.rodadas == ETAPAS
    assert set(pipeline.foto()) == PUBLICADOS
    assert pipeline.registro() == [("a", True)]
    assert pipeline.novas == [False]
    # Nenhuma etapa gravou nas pastas publicadas, e a troca para a carga foi desfeita.
    publicas = {pipeline.raiz / "reports", pipeline.raiz / "models"}
    assert not publicas & set(pipeline.destinos)
    assert config.REPORTS_DIR == pipeline.raiz / "reports"
    assert not list(pipeline.raiz.glob("*/.all"))


def test_tempos_por_etapa_e_total_sem_download(
    pipeline: Pipeline, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Duração da etapa i: i + 1 segundos.
    marcas = iter(t for i in range(7) for t in (100 * i, 100 * i + i + 1))
    monkeypatch.setattr("projeto_a.__main__.time.perf_counter", lambda: next(marcas))
    # A etapa i começa no minuto i: com o relógio real, todas começariam no mesmo segundo.
    inicios = [datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=i) for i in range(7)]
    relogio = iter(inicios)
    monkeypatch.setattr(
        "projeto_a.__main__.datetime", SimpleNamespace(now=lambda tz: next(relogio))
    )

    assert main(["all"]) == 0

    linhas = ler_tempos(pipeline)
    assert list(linhas[0]) == ["etapa", "segundos", "inicio", "pct"]
    assert [(li["etapa"], float(li["segundos"])) for li in linhas] == [
        *((etapa, i + 1) for i, etapa in enumerate(ETAPAS)),
        ("total_sem_download", 2 + 3 + 4 + 5 + 6 + 7),
    ]
    assert {li["pct"] for li in linhas} == {"10"}
    assert pipeline.pct == [10]
    # O total começa com a primeira etapa que ele soma.
    assert [datetime.fromisoformat(li["inicio"]) for li in linhas] == [*inicios, inicios[1]]


def test_manifesto_e_o_da_carga_mesmo_que_o_bruto_mude(pipeline: Pipeline, tmp_path: Path) -> None:
    assert main(["all"]) == 0
    esperado = tmp_path / "esperado.json"
    gravar_manifest(ITENS, esperado)
    assert (pipeline.raiz / "reports/manifest_dados.json").read_bytes() == esperado.read_bytes()


def test_sem_download_pula_baixar_e_registra_zero(pipeline: Pipeline) -> None:
    assert main(["all", "--sem-download"]) == 0
    assert pipeline.rodadas == ETAPAS[1:]
    linhas = ler_tempos(pipeline)
    assert [li["etapa"] for li in linhas] == [*ETAPAS, "total_sem_download"]
    assert float(linhas[0]["segundos"]) == 0


@pytest.mark.parametrize("etapa", ETAPAS)
def test_falha_para_na_etapa_e_preserva_o_conjunto_publicado(
    pipeline: Pipeline, etapa: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["all"]) == 0
    antes = pipeline.foto()
    pipeline.lote, pipeline.falha = "b", etapa
    pipeline.rodadas.clear()

    assert main(["all", "--nova-avaliacao"]) == 1

    assert pipeline.rodadas == ETAPAS[: ETAPAS.index(etapa) + 1]
    assert f"falhou em {etapa}" in capsys.readouterr().err
    depois = pipeline.foto()
    if etapa in ("avaliar-teste", "figuras"):
        # Só o registro muda: a entrada iniciada fica incompleta e retomável.
        assert pipeline.registro() == [("a", True), ("b", False)]
        antes.pop("reports/teste_registro.json")
        depois.pop("reports/teste_registro.json")
    assert depois == antes
    assert config.REPORTS_DIR == pipeline.raiz / "reports"


def test_primeira_execucao_com_falha_nao_deixa_saidas(pipeline: Pipeline) -> None:
    pipeline.falha = "treinar"
    assert main(["all"]) == 1
    assert pipeline.foto() == {}


def test_outro_contexto_e_recusado_sem_mudar_nada(
    pipeline: Pipeline, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["all"]) == 0
    antes = pipeline.foto()
    pipeline.lote = "b"

    assert main(["all"]) == 1

    assert pipeline.novas == [False, False]
    assert "outro contexto" in capsys.readouterr().err
    assert pipeline.foto() == antes


def test_entrada_incompleta_e_concluida_uma_vez_sem_nova_autorizacao(pipeline: Pipeline) -> None:
    assert main(["all"]) == 0
    pipeline.lote, pipeline.falha = "b", "figuras"
    assert main(["all", "--nova-avaliacao"]) == 1

    pipeline.falha = None
    assert main(["all"]) == 0
    assert pipeline.registro() == [("a", True), ("b", True)]
    assert pipeline.novas == [False, True, False]
    registro = pipeline.foto()["reports/teste_registro.json"]

    assert main(["all"]) == 0
    assert pipeline.foto()["reports/teste_registro.json"] == registro


def test_sobras_de_uma_execucao_morta_nao_sao_publicadas(pipeline: Pipeline) -> None:
    for sub in ("reports", "models"):
        sobra = pipeline.raiz / sub / ".all/novo/sobra.csv"
        sobra.parent.mkdir(parents=True)
        sobra.touch()
    assert main(["all"]) == 0
    assert set(pipeline.foto()) == PUBLICADOS
