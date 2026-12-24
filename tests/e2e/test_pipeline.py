"""E2E-01 a E2E-03: `all --sem-download` com dados sintéticos, num schema e em pastas próprios."""

import csv
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import make_url, text

from projeto_a.config import RAIZ, get_database_url
from projeto_a.db import criar_engine
from projeto_a.download import MANIFEST
from tests.fixtures.sintetico import cenario_volumoso, gravar_lote

pytestmark = [pytest.mark.integration, pytest.mark.e2e]

ETAPAS = [
    "baixar",
    "carregar",
    "variaveis",
    "hipoteses",
    "treinar",
    "avaliar-teste",
    "figuras",
]
FIGURAS = {f"figuras/{n}.png" for n in ("calibracao", "captura", "cortes", "estabilidade", "km")}
RELATORIOS = {
    # Feature 01
    "qualidade_carga.csv",
    # Feature 02
    "populacao_cortes.csv",
    "hipotese_canal.csv",
    "km_logrank.csv",
    "km_sobrevivencia.csv",
    # Feature 03
    "validacao.csv",
    "estabilidade.csv",
    "metricas_teste.csv",
    "diferencas_teste.csv",
    "captura.csv",
    "calibracao.csv",
    "auditoria.csv",
    "importancia.csv",
    "teste_registro.json",
    # Feature 04
    "manifest_dados.json",
    "tempos.csv",
    *FIGURAS,
}
MODELOS = {"manifest_modelos.json", "modelos.joblib"}
REGISTRO = "reports/teste_registro.json"
TEMPOS = "reports/tempos.csv"

Foto = dict[str, str]


def tabelas(url: str, schema: str) -> dict[str, str]:
    """Nome e resumo do conteúdo de cada tabela do schema."""
    engine = criar_engine(url)
    with engine.connect() as conn:
        nomes = conn.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = :s ORDER BY 1"), {"s": schema}
        ).all()
        resumos = {
            nome: conn.scalar(
                text(
                    "SELECT coalesce(md5(string_agg(t::text, '|' ORDER BY t::text)), '')"
                    f' FROM "{schema}"."{nome}" t'
                )
            )
            for nome in nomes
        }
    engine.dispose()
    return resumos


def estado_real() -> dict[str, object]:
    """O que o teste não pode mudar: o schema `public` e os `reports/` e `models/` do projeto."""
    engine = criar_engine(get_database_url())
    with engine.connect() as conn:
        # Sem ler as linhas, que são milhões: uma carga troca o arquivo da staging e os metadados.
        publicas = conn.execute(
            text(
                "SELECT relname, relkind::text, relfilenode FROM pg_class"
                " WHERE relnamespace = 'public'::regnamespace ORDER BY 1"
            )
        ).all()
        metadados = None
        if any(nome == "metadados_pipeline" for nome, *_ in publicas):
            metadados = conn.execute(
                text("SELECT etapa, conteudo::text FROM public.metadados_pipeline ORDER BY 1")
            ).all()
    engine.dispose()
    return {"public": publicas, "metadados": metadados, "arquivos": foto(RAIZ)}


def foto(pasta: Path) -> Foto:
    return {
        arquivo.relative_to(pasta).as_posix(): sha256(arquivo.read_bytes()).hexdigest()
        for sub in ("reports", "models")
        for arquivo in (pasta / sub).rglob("*")
        if arquivo.is_file()
    }


@contextmanager
def schema_proprio() -> Iterator[tuple[str, str]]:
    """Schema `e2e_<uuid>` e a URL que só enxerga ele. É apagado também depois de um erro."""
    schema = f"e2e_{uuid4().hex}"
    url = make_url(get_database_url()).update_query_dict({"options": f"-csearch_path={schema}"})
    administrador = criar_engine(get_database_url())
    with administrador.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    try:
        yield schema, url.render_as_string(hide_password=False)
    finally:
        with administrador.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        administrador.dispose()


class Ambiente:
    """Um pipeline isolado: schema, dados brutos, relatórios e modelos próprios."""

    def __init__(self, pasta: Path, schema: str, url: str) -> None:
        self.pasta, self.schema, self.url = pasta, schema, url

    def rodar(self, *argumentos: str, antes: str = "") -> subprocess.CompletedProcess[str]:
        """`python -m projeto_a all --sem-download` em subprocesso.

        `antes` é código executado no processo antes da CLI, para simular uma falha.
        """
        comando = ["-m", "projeto_a"]
        if antes:
            comando = [
                "-c",
                f"import sys\nfrom projeto_a import __main__ as cli\n{antes}\nsys.exit(cli.main())",
            ]
        ambiente = {
            "DATABASE_URL": self.url,
            "PROJETO_A_RAW_DIR": str(self.pasta / "raw"),
            "PROJETO_A_REPORTS_DIR": str(self.pasta / "reports"),
            "PROJETO_A_MODELS_DIR": str(self.pasta / "models"),
            "PYTHONIOENCODING": "utf-8",
        }
        return subprocess.run(
            [sys.executable, *comando, "all", "--sem-download", *argumentos],
            env=os.environ | ambiente,
            capture_output=True,
            encoding="utf-8",
        )

    def foto(self) -> Foto:
        return foto(self.pasta)

    def tabelas(self) -> dict[str, str]:
        return tabelas(self.url, self.schema)

    def registro(self) -> list[dict[str, object]]:
        return json.loads((self.pasta / REGISTRO).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ambiente(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Ambiente]:
    """Pipeline com o lote A publicado. No fim, confere que nada fora dele mudou."""
    pasta = tmp_path_factory.mktemp("e2e")
    antes = estado_real()
    try:
        with schema_proprio() as (schema, url):
            engine = criar_engine(url)
            with engine.connect() as conn:
                assert conn.scalar(text("SELECT current_schema()")) == schema
            engine.dispose()
            gravar_lote(pasta / "raw", *cenario_volumoso())
            isolado = Ambiente(pasta, schema, url)
            resultado = isolado.rodar()
            assert resultado.returncode == 0, resultado.stderr
            yield isolado
    finally:
        assert not tabelas(get_database_url(), schema)
        assert estado_real() == antes


def test_publica_relatorios_figuras_modelos_tempos_e_manifesto(ambiente: Ambiente) -> None:
    assert set(ambiente.foto()) == {
        *(f"reports/{nome}" for nome in RELATORIOS),
        *(f"models/{nome}" for nome in MODELOS),
    }
    reports = ambiente.pasta / "reports"
    assert not (reports / ".all").exists()
    for nome in FIGURAS:
        assert (reports / nome).read_bytes().startswith(b"\x89PNG")
    bruto = ambiente.pasta / "raw" / MANIFEST
    assert (reports / "manifest_dados.json").read_bytes() == bruto.read_bytes()

    with (reports / "tempos.csv").open(encoding="utf-8", newline="") as arquivo:
        tempos = list(csv.DictReader(arquivo))
    assert [t["etapa"] for t in tempos] == [*ETAPAS, "total_sem_download"]
    segundos = [float(t["segundos"]) for t in tempos]
    assert segundos[0] == 0
    assert segundos[-1] == pytest.approx(sum(segundos[1:-1]))
    assert segundos[-1] > 0
    assert {t["pct"] for t in tempos} == {"10"}
    assert all(datetime.fromisoformat(t["inicio"]) for t in tempos)

    [entrada] = ambiente.registro()
    metricas = (reports / "metricas_teste.csv").read_bytes()
    assert entrada["sha256_metricas"] == sha256(metricas).hexdigest()


def test_figuras_citadas_no_readme_sao_geradas(ambiente: Ambiente) -> None:
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    citadas = set(re.findall(r"reports/(figuras/[\w-]+\.png)", readme))
    assert citadas <= FIGURAS


@pytest.mark.parametrize("problema", ["sem_zip", "sem_manifesto", "hash_divergente"])
def test_lote_invalido_para_antes_das_tabelas_e_das_saidas(
    ambiente: Ambiente, problema: str
) -> None:
    raw = ambiente.pasta / "raw"
    zip_2026 = raw / "operacoestesourodireto2026.zip"
    alvo = raw / MANIFEST if problema == "sem_manifesto" else zip_2026
    original = alvo.read_bytes()
    fotos, banco = ambiente.foto(), ambiente.tabelas()
    try:
        if problema == "hash_divergente":
            alvo.write_bytes(original + b"\0")
        else:
            alvo.unlink()
        resultado = ambiente.rodar()
    finally:
        alvo.write_bytes(original)

    assert resultado.returncode == 1
    esperado = {"sem_manifesto": MANIFEST, "hash_divergente": "sha256 diferente"}
    assert esperado.get(problema, zip_2026.name) in resultado.stderr
    assert "Traceback" not in resultado.stderr
    assert ambiente.foto() == fotos
    assert ambiente.tabelas() == banco


def test_repetir_o_mesmo_lote_da_os_mesmos_arquivos(ambiente: Ambiente) -> None:
    """É o caminho da reprodução real: registro completo e intacto."""
    antes = ambiente.foto()
    resultado = ambiente.rodar()
    assert resultado.returncode == 0, resultado.stderr
    depois = ambiente.foto()
    # O joblib não promete bytes iguais; o manifesto dos modelos identifica o conteúdo.
    for nome in (TEMPOS, "models/modelos.joblib"):
        antes.pop(nome)
        depois.pop(nome)
    assert depois == antes


def test_lote_b_recusado_autorizado_com_falha_e_retomado(ambiente: Ambiente) -> None:
    """B só difere de A nas operações do alvo do teste."""
    operacoes, cadastro = cenario_volumoso()
    fim = datetime(2026, 5, 31)
    do_teste = [i for i, op in enumerate(operacoes["2026"])
                if datetime.strptime(op[1], "%d/%m/%Y") > fim]  # fmt: skip
    # A última operação garante a cobertura até 30/11/2026 e fica.
    retiradas = set(do_teste[:-1][::20])
    operacoes["2026"] = [op for i, op in enumerate(operacoes["2026"]) if i not in retiradas]
    assert retiradas
    publicado = ambiente.foto()
    [entrada_a] = ambiente.registro()
    gravar_lote(ambiente.pasta / "raw", operacoes, cadastro)

    recusado = ambiente.rodar()
    assert recusado.returncode == 1
    assert "outro contexto" in recusado.stderr
    assert ambiente.foto() == publicado

    falha = (
        "def falhar(reports):\n    raise OSError('falha simulada nas figuras')\n"
        "cli.gerar_todas = falhar"
    )
    interrompido = ambiente.rodar("--nova-avaliacao", antes=falha)
    assert interrompido.returncode == 1
    assert "falha simulada nas figuras" in interrompido.stderr
    com_falha = ambiente.foto()
    assert com_falha.pop(REGISTRO) != publicado[REGISTRO]
    assert com_falha == {nome: h for nome, h in publicado.items() if nome != REGISTRO}
    primeira, segunda = ambiente.registro()
    assert primeira == entrada_a
    assert segunda["sha256_metricas"] is None
    assert segunda["metricas_referencia"] is None

    retomado = ambiente.rodar()
    assert retomado.returncode == 0, retomado.stderr
    primeira, concluida = ambiente.registro()
    assert primeira == entrada_a
    metricas = (ambiente.pasta / "reports/metricas_teste.csv").read_bytes()
    assert concluida["sha256_metricas"] == sha256(metricas).hexdigest()
    pendentes = {"sha256_metricas": None, "metricas_referencia": None}
    assert concluida | pendentes == segunda
    final = ambiente.foto()
    assert set(final) == set(publicado)
    for nome in ("metricas_teste.csv", "manifest_dados.json", "figuras/captura.png"):
        assert final[f"reports/{nome}"] != publicado[f"reports/{nome}"]
    bruto = ambiente.pasta / "raw" / MANIFEST
    manifesto = ambiente.pasta / "reports/manifest_dados.json"
    assert manifesto.read_bytes() == bruto.read_bytes()


def test_schema_proprio_some_mesmo_com_erro() -> None:
    with pytest.raises(RuntimeError), schema_proprio() as (schema, url):
        engine = criar_engine(url)
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE sobra (x int)"))
        engine.dispose()
        assert list(tabelas(url, schema)) == ["sobra"]
        raise RuntimeError
    engine = criar_engine(get_database_url())
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT to_regnamespace(:s)"), {"s": schema}) is None
    engine.dispose()
