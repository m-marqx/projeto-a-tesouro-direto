"""Comando `atualizar` de ponta a ponta, com o portal falso (OPC-05 a OPC-07)."""

import json
import re
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from projeto_a import config, download, mensal, versoes
from projeto_a.__main__ import main
from projeto_a.amostra import na_amostra
from projeto_a.config import DATASET_CADASTRO, DATASET_OPERACOES
from projeto_a.congelado import Avaliado
from projeto_a.db import SQL_DIR, CargaError
from tests.fixtures.portal_falso import PortalFalso, portal_falso
from tests.fixtures.sintetico import (
    Lote,
    ate_janeiro_de_2027,
    cenario_volumoso,
    codigos_na_amostra,
    gravar_lote,
    investidor,
    operacao,
)
from tests.integration.conftest import foto, manifesto, resumo_do_schema

pytestmark = pytest.mark.integration

ZIP_2026 = "operacoestesourodireto2026.zip"
ZIP_2027 = "operacoestesourodireto2027.zip"
LINHAS_E_LOTE = """
SELECT 'risco' AS tabela, xmin::text, r::text FROM risco_atual AS r
UNION ALL SELECT 'lote', xmin::text, l::text FROM ultimo_lote_aplicado AS l
ORDER BY 1, 3
"""


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


@pytest.fixture(scope="module")
def lote_a() -> tuple[Lote, Lote]:
    return cenario_volumoso()


@pytest.fixture
def portal(
    saida_avaliada: Path, lote_a: tuple[Lote, Lote], monkeypatch: pytest.MonkeyPatch
) -> Iterator[PortalFalso]:
    """Portal com o lote A, os mesmos arquivos que estão em `data/raw`."""
    with portal_falso() as portal:
        monkeypatch.setattr(download, "API_URL", portal.api)
        monkeypatch.setattr(download, "PAUSA_S", 0)
        gravar_lote(saida_avaliada / "raw", *lote_a)
        publicar_no_portal(portal, saida_avaliada / "origem_a", *lote_a)
        yield portal


def publicar_no_portal(
    portal: PortalFalso,
    pasta: Path,
    operacoes: Lote,
    cadastro: Lote,
    last_modified: str = "2026-12-05T13:00:00",
) -> None:
    for item in gravar_lote(pasta, operacoes, cadastro):
        nome = item.url.rsplit("/", 1)[-1]
        corpo = (pasta / nome).read_bytes()
        if portal.corpos.get(nome) != [corpo]:
            portal.publicar(item.dataset, item.nome, nome, corpo, last_modified)


def publicar_b(portal: PortalFalso, saida: Path, lote_a: tuple[Lote, Lote]) -> None:
    """O arquivo de 2026 ganha outra compra de cada um dos 500 primeiros investidores."""
    operacoes, cadastro = lote_a
    codigos = sorted({op[0] for op in operacoes["2026"]})[:500]
    novas = [operacao(codigo, "30/11/2026") for codigo in codigos]
    lote_b = operacoes | {"2026": [*operacoes["2026"], *novas]}
    publicar_no_portal(portal, saida / "origem_b", lote_b, cadastro, "2026-12-20T13:00:00")


@pytest.fixture
def rodar(
    engine: Engine, saida_avaliada: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., int]:
    """Roda `atualizar` em `hoje` e confere que nada do experimento mudou."""

    def _rodar(hoje: date = date(2026, 12, 23)) -> int:
        class Hoje(date):
            @classmethod
            def today(cls) -> date:
                return hoje

        monkeypatch.setattr("projeto_a.__main__.date", Hoje)
        antes = estado(engine, saida_avaliada)
        assert antes[0]["operacoes"][0] > 1000
        assert "reports/teste_registro.json" in antes[1]
        codigo = main(["atualizar"])
        assert estado(engine, saida_avaliada) == antes
        assert config.ANOS_OPERACOES == (2023, 2024, 2025, 2026)
        with engine.connect() as conn:
            assert trava_livre(conn)
        return codigo

    return _rodar


def estado(engine: Engine, saida: Path) -> tuple[dict, dict, dict]:
    """Tudo que é do experimento: o schema dele, os modelos, os relatórios e os dados brutos."""
    brutos = {a.name: a.read_bytes() for a in (saida / "raw").iterdir()}
    return resumo_do_schema(engine), foto(saida), brutos


def trava_livre(conn: object) -> bool:
    return conn.scalar(
        text("SELECT pg_try_advisory_xact_lock(hashtext(:schema))"), {"schema": mensal.SCHEMA}
    )


def publicado(engine: Engine) -> list[tuple]:
    """Linhas de risco e lote com a transação que gravou cada uma."""
    with engine.connect() as conn:
        return conn.execute(text(LINHAS_E_LOTE)).all()


def lote_aplicado(engine: Engine) -> dict:
    with engine.connect() as conn:
        return conn.scalar(text("SELECT identidade FROM ultimo_lote_aplicado"))


def sha256_de(lote: dict, arquivo: str) -> str:
    return next(sha for _, id_, sha in lote["dados"] if id_ == f"id-{arquivo}")


def test_primeira_execucao_aplica_e_a_segunda_nao_grava_nada(
    engine: Engine,
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    rodar: Callable[..., int],
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level("INFO")
    with engine.begin() as conn:  # o comando cria o schema
        conn.execute(text(f"DROP SCHEMA {mensal.SCHEMA} CASCADE"))
    assert rodar() == 0
    primeira = publicado(engine_mensal)
    with engine_mensal.connect() as conn:
        n, cortes, decis, impressoes, na_populacao = conn.execute(
            text(
                "SELECT count(*), array_agg(DISTINCT corte), array_agg(DISTINCT decil),"
                " array_agg(DISTINCT impressao),"
                " count(*) FILTER (WHERE codigo_investidor IN (SELECT codigo_investidor"
                "   FROM populacao)) FROM risco_atual"
            )
        ).one()
        assert conn.scalar(text("SELECT count(*) FROM populacao")) == n
    assert n == na_populacao > 500
    assert cortes == [date(2026, 11, 30)]
    assert decis == list(range(1, 11))
    assert impressoes == [manifesto(saida_avaliada)["impressao"]]
    assert lote_aplicado(engine_mensal)["corte"] == "2026-11-30"
    assert f"{n} linhas gravadas" in caplog.text
    assert f"{ZIP_2026}: baixado" in caplog.text

    baixados = len(portal.downloads)
    caplog.clear()
    assert rodar() == 0
    assert publicado(engine_mensal) == primeira
    assert len(portal.downloads) == baixados
    assert "nada a gravar" in caplog.text
    assert "linhas gravadas" not in caplog.text
    assert capfd.readouterr().out.strip() == ""


def test_log_so_tem_os_numeros_esperados(
    engine_mensal: Engine,
    portal: PortalFalso,
    rodar: Callable[..., int],
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Tirados os números permitidos, não sobra nenhum: um código de investidor sobraria."""
    caplog.set_level("INFO")
    assert rodar() == 0
    assert rodar() == 0
    saida = capfd.readouterr()
    texto = "\n".join([*caplog.messages, saida.out, saida.err])
    assert "linhas gravadas" in texto
    permitidos = (
        r"^(investidores|operacoes)tesourodireto(ate)?\d{4}\.zip:"
        r"|baixado, \d+ bytes$"
        r"|\d+ linhas carregadas$"
        r"|^Corte 2026-11-30: (\d+ linhas gravadas em risco_atual, probabilidade média 0\.\d{4}$)?"
    )
    assert re.findall(r".*\d.*", re.sub(permitidos, "", texto, flags=re.M)) == []


def falhar_na_pontuacao(monkeypatch: pytest.MonkeyPatch, _engine: Engine) -> Callable[[], None]:
    original = mensal.pontuar

    def pontuar(*_: object) -> None:
        raise CargaError("falha simulada")

    monkeypatch.setattr(mensal, "pontuar", pontuar)
    return lambda: monkeypatch.setattr(mensal, "pontuar", original)


def falhar_entre_as_escritas(_: pytest.MonkeyPatch, engine: Engine) -> Callable[[], None]:
    def executar(*comandos: str) -> None:
        with engine.begin() as conn:
            for comando in comandos:
                conn.execute(text(comando))

    executar(
        "CREATE FUNCTION recusar() RETURNS trigger LANGUAGE plpgsql AS"
        " $$ BEGIN RAISE EXCEPTION 'falha simulada'; END $$",
        "CREATE TRIGGER t BEFORE INSERT ON ultimo_lote_aplicado"
        " FOR EACH ROW EXECUTE FUNCTION recusar()",
    )
    return lambda: executar("DROP TRIGGER t ON ultimo_lote_aplicado")


@pytest.mark.parametrize("falhar", [falhar_na_pontuacao, falhar_entre_as_escritas])
def test_lote_b_com_falha_e_retomado_do_cache_e_publicado_uma_vez(
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    lote_a: tuple[Lote, Lote],
    rodar: Callable[..., int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    falhar: Callable[[pytest.MonkeyPatch, Engine], Callable[[], None]],
) -> None:
    assert rodar() == 0
    do_a, id_a = publicado(engine_mensal), lote_aplicado(engine_mensal)

    publicar_b(portal, saida_avaliada, lote_a)
    consertar = falhar(monkeypatch, engine_mensal)
    portal.downloads.clear()
    assert rodar() == 1
    assert "falha simulada" in capsys.readouterr().err
    assert portal.downloads == [ZIP_2026]
    assert publicado(engine_mensal) == do_a

    consertar()
    portal.downloads.clear()
    assert rodar() == 0
    assert portal.downloads == []
    do_b, id_b = publicado(engine_mensal), lote_aplicado(engine_mensal)
    assert {linha[1] for linha in do_b}.isdisjoint({linha[1] for linha in do_a})
    assert len({linha[1] for linha in do_b}) == 1  # tudo numa transação
    assert sha256_de(id_a, ZIP_2026) != sha256_de(id_b, ZIP_2026)
    assert [linha[2] for linha in do_b] != [linha[2] for linha in do_a]

    assert rodar() == 0
    assert publicado(engine_mensal) == do_b


def test_risco_atual_apagada_e_recalculada(
    engine_mensal: Engine, portal: PortalFalso, rodar: Callable[..., int]
) -> None:
    assert rodar() == 0
    antes = [linha[2] for linha in publicado(engine_mensal)]
    with engine_mensal.begin() as conn:
        conn.execute(text("DROP TABLE risco_atual"))
    portal.downloads.clear()
    assert rodar() == 0
    assert portal.downloads == []
    assert [linha[2] for linha in publicado(engine_mensal)] == antes


def test_recalculo_agendado_nao_mexe_no_lote(
    engine: Engine, engine_mensal: Engine, portal: PortalFalso, rodar: Callable[..., int]
) -> None:
    assert rodar() == 0
    antes = publicado(engine_mensal)
    agenda = (SQL_DIR / "900_agenda.sql").read_text(encoding="utf-8")
    chamada = re.search(r"'(CALL [^']+)'", agenda)[1].replace("mensal.", f"{mensal.SCHEMA}.")
    with engine_mensal.begin() as conn:
        conn.execute(text("DELETE FROM base_modelo"))
    # Como no pg_cron, a chamada vem de uma conexão com outro `search_path`.
    with engine.begin() as conn:
        conn.execute(text(chamada))
    with engine_mensal.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM base_modelo")) > 500
    assert publicado(engine_mensal) == antes
    assert rodar() == 0
    assert publicado(engine_mensal) == antes


def test_precos_de_compra_invertidos_param_antes_de_publicar(
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    lote_a: tuple[Lote, Lote],
    rodar: Callable[..., int],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AD-005: se a venda passa a ter o preço maior, `C` pode não ser mais a compra."""
    assert rodar() == 0
    antes = publicado(engine_mensal)
    operacoes, cadastro = lote_a
    invertidas = {
        ano: [[*op[:5], "990,00", *op[6:]] if op[7] == "V" else op for op in linhas]
        for ano, linhas in operacoes.items()
    }
    publicar_no_portal(
        portal, saida_avaliada / "invertido", invertidas, cadastro, "2026-12-20T13:00:00"
    )
    assert rodar() == 1
    assert "QUA-01" in capsys.readouterr().err
    assert publicado(engine_mensal) == antes


def test_codigo_que_muda_durante_a_execucao_nao_publica(
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    lote_a: tuple[Lote, Lote],
    rodar: Callable[..., int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert rodar() == 0
    antes = publicado(engine_mensal)
    publicar_b(portal, saida_avaliada, lote_a)
    original = mensal.pontuar

    def pontuar(*args: object) -> object:
        # Outra lista de arquivos dá outra versão, como uma edição no meio da carga.
        monkeypatch.setitem(versoes.ETAPAS, "mensal", (("mensal",), range(0), "atualizar"))
        return original(*args)

    monkeypatch.setattr(mensal, "pontuar", pontuar)
    assert rodar() == 1
    assert "python -m projeto_a atualizar" in capsys.readouterr().err
    assert publicado(engine_mensal) == antes


def test_historico_e_amostra_sao_os_do_modelo(
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    lote_a: tuple[Lote, Lote],
    rodar: Callable[..., int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Um modelo com m = 17 e amostra de 20%, em vez dos 12 e 10% de hoje."""
    original = mensal.carregar_avaliado

    def carregar_avaliado(*args: object) -> Avaliado:
        avaliado = original(*args)
        amostra = avaliado.contexto["amostra"] | {"pct": 20}
        return avaliado._replace(
            contexto=avaliado.contexto | {"meses_historico_vencimentos": 17, "amostra": amostra}
        )

    monkeypatch.setattr(mensal, "carregar_avaliado", carregar_avaliado)
    operacoes, cadastro = lote_a
    de_fora = [c for c in codigos_na_amostra(200, pct=20) if not na_amostra(c, 10)]
    assert len(de_fora) > 50
    operacoes = operacoes | {
        "2026": [*operacoes["2026"], *(operacao(c, "30/11/2026") for c in de_fora)]
    }
    cadastro = cadastro | {
        "de 2018": [*cadastro["de 2018"], *(investidor(c, "10/02/2018") for c in de_fora)]
    }
    publicar_no_portal(portal, saida_avaliada / "outra_amostra", operacoes, cadastro)
    assert rodar() == 0
    with engine_mensal.connect() as conn:
        assert conn.execute(
            text("SELECT inicio_vencimentos, meses_historico_vencimentos FROM cortes")
        ).all() == [(date(2025, 6, 30), 17)]
        pontuados = set(conn.scalars(text("SELECT codigo_investidor FROM risco_atual")))
    assert pontuados.issuperset(de_fora)
    assert lote_aplicado(engine_mensal)["amostra"]["pct"] == 20


def test_virada_do_ano_aplica_o_corte_de_janeiro(
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    lote_a: tuple[Lote, Lote],
    rodar: Callable[..., int],
) -> None:
    publicar_no_portal(portal, saida_avaliada / "origem_2027", *ate_janeiro_de_2027(*lote_a))
    assert rodar(date(2027, 2, 10)) == 0
    assert ZIP_2027 in portal.downloads
    aplicado = lote_aplicado(engine_mensal)
    assert aplicado["corte"] == "2027-01-31"
    assert ZIP_2027 in {id_.removeprefix("id-") for _, id_, _ in aplicado["dados"]}
    with engine_mensal.connect() as conn:
        assert conn.scalars(text("SELECT DISTINCT corte FROM risco_atual")).all() == [
            date(2027, 1, 31)
        ]


def test_em_janeiro_o_corte_de_dezembro_nao_pede_as_operacoes_de_2027(
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    lote_a: tuple[Lote, Lote],
    rodar: Callable[..., int],
) -> None:
    publicar_no_portal(portal, saida_avaliada / "origem_2027", *ate_janeiro_de_2027(*lote_a))
    assert rodar(date(2027, 1, 10)) == 0
    assert ZIP_2027 not in portal.downloads
    assert lote_aplicado(engine_mensal)["corte"] == "2026-12-31"


def test_portal_fora_do_ar_mantem_o_lote(
    engine_mensal: Engine,
    portal: PortalFalso,
    rodar: Callable[..., int],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert rodar() == 0
    antes = publicado(engine_mensal)
    portal.status = 503
    assert rodar() == 1
    assert "503" in capsys.readouterr().err
    assert publicado(engine_mensal) == antes


def test_mes_ainda_nao_publicado_mantem_o_lote(
    engine_mensal: Engine,
    portal: PortalFalso,
    rodar: Callable[..., int],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert rodar() == 0
    antes = publicado(engine_mensal)
    assert rodar(date(2027, 1, 10)) == 1
    erro = capsys.readouterr().err
    assert "2026-11-30" in erro
    assert "2026-12-31" in erro
    assert publicado(engine_mensal) == antes
    # O lote anterior continua vigente para o corte dele.
    assert rodar() == 0
    assert publicado(engine_mensal) == antes


def test_modelo_incompativel_para_antes_do_portal_e_do_schema(
    engine: Engine,
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    rodar: Callable[..., int],
    capsys: pytest.CaptureFixture[str],
) -> None:
    with engine.begin() as conn:
        conn.execute(text(f"DROP SCHEMA {mensal.SCHEMA} CASCADE"))
    gravado = manifesto(saida_avaliada)
    gravado["contexto"]["pipeline"]["versao_modelagem"] = "0" * 64
    (saida_avaliada / "models/manifest_modelos.json").write_text(
        json.dumps(gravado), encoding="utf-8"
    )
    assert rodar() == 1
    assert "treinar" in capsys.readouterr().err
    assert portal.consultas == []
    assert not (saida_avaliada / "mensal").exists()
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT to_regnamespace(:s)::text"), {"s": mensal.SCHEMA}) is None


def test_trava_ocupada_para_antes_do_portal(
    engine: Engine,
    engine_mensal: Engine,
    saida_avaliada: Path,
    portal: PortalFalso,
    capsys: pytest.CaptureFixture[str],
) -> None:
    antes = estado(engine, saida_avaliada)
    with engine_mensal.connect() as dona:
        assert dona.scalar(text("SELECT pg_try_advisory_lock(hashtext(current_schema()))"))
        assert main(["atualizar"]) == 1
        dona.execute(text("SELECT pg_advisory_unlock_all()"))
    assert "em curso" in capsys.readouterr().err
    assert estado(engine, saida_avaliada) == antes
    assert portal.consultas == []
    assert not (saida_avaliada / "mensal").exists()


def test_consulta_ao_portal_so_acontece_com_a_trava(
    engine: Engine,
    engine_mensal: Engine,
    portal: PortalFalso,
    rodar: Callable[..., int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    livres = []
    original = mensal.baixar_bases

    def baixar(*args: object) -> Path:
        with engine.connect() as conn:
            livres.append(trava_livre(conn))
        return original(*args)

    monkeypatch.setattr(mensal, "baixar_bases", baixar)
    assert rodar() == 0
    assert livres == [False]
    assert portal.consultas == [DATASET_CADASTRO, DATASET_OPERACOES]
