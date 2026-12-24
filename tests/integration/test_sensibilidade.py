"""`sensibilidade` pela CLI no cenário volumoso (OPC-01 a OPC-04).

O cenário é carregado uma vez para o módulo: quem altera o banco o devolve como estava.
"""

import json
import re
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import Connection, Engine, event, text

from projeto_a import sensibilidade, variaveis
from projeto_a.__main__ import main
from projeto_a.cortes import CORTE_TESTE
from projeto_a.db import executar_sql
from projeto_a.modelos import CANDIDATOS
from projeto_a.sensibilidade import ler_proximas, montar_janelas, rotular
from tests.integration.conftest import apontar, foto, ler_csv, resumo_do_schema

pytestmark = pytest.mark.integration

COMANDO = ["sensibilidade"]
CSV = "reports/sensibilidade_janela.csv"
VALIDACAO = "reports/validacao.csv"
REGISTRO = "reports/teste_registro.json"
METRICAS = ("taxa_base", "pr_auc", "roc_auc", "brier", "captura_10")


@pytest.fixture(autouse=True)
def banco_limpo() -> None:
    """Substitui a limpeza por teste: o cenário volumoso vale para o módulo."""


@pytest.fixture
def sem_ajuste(monkeypatch: pytest.MonkeyPatch) -> None:
    """Falha o teste se algum modelo chegar a ser ajustado."""

    def ajustar(*args: object) -> None:
        raise AssertionError("nenhum ajuste podia começar")

    monkeypatch.setattr(sensibilidade, "ajustar", ajustar)


@pytest.fixture(scope="module")
def publicado(avaliado: Path) -> bytes:
    """CSV de uma execução com sucesso, com as saídas em `avaliado`, apagado em seguida."""
    with pytest.MonkeyPatch.context() as sessao:
        apontar(sessao, avaliado)
        assert main(COMANDO) == 0
    conteudo = (avaliado / CSV).read_bytes()
    (avaliado / CSV).unlink()
    return conteudo


def test_publica_18_linhas_e_nada_mais_muda(
    engine: Engine, saida_avaliada: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arquivos, banco = foto(saida_avaliada), resumo_do_schema(engine)
    assert main(COMANDO) == 0
    assert capsys.readouterr().out.splitlines() == [str(saida_avaliada / CSV)]

    depois = foto(saida_avaliada)
    assert depois.pop(CSV)
    assert depois == arquivos
    assert resumo_do_schema(engine) == banco

    linhas = ler_csv(saida_avaliada / CSV)
    assert list(linhas[0]) == [
        "janela_meses", "modelo", "cortes_de_treino", "n", "taxa_base", "pr_auc", "roc_auc",
        "brier", "captura_10", "fim_alvo", "sobrepoe_teste",
    ]  # fmt: skip
    assert [(li["janela_meses"], li["modelo"]) for li in linhas] == [
        (meses, modelo) for meses in ("3", "6", "12") for modelo in CANDIDATOS
    ]
    por_janela = {
        (li["janela_meses"], li["cortes_de_treino"], li["fim_alvo"], li["sobrepoe_teste"])
        for li in linhas
    }
    assert por_janela == {
        ("3", "2023-12-31;2024-06-30;2024-12-31", "2025-09-30", "False"),
        ("6", "2023-12-31;2024-06-30;2024-12-31", "2025-12-31", "False"),
        ("12", "2023-12-31;2024-06-30", "2026-06-30", "True"),
    }
    assert all(re.fullmatch(r"\d\.\d{6}", li[m]) for li in linhas for m in METRICAS)

    validacao = ler_csv(saida_avaliada / VALIDACAO)
    comuns = ("modelo", "cortes_de_treino", "n", *METRICAS)
    assert [{c: li[c] for c in comuns} for li in linhas[6:12]] == [
        {c: li[c] for c in comuns} for li in validacao
    ]
    assert len({li["n"] for li in linhas}) == 1
    taxas = [float(linhas[i]["taxa_base"]) for i in (0, 6, 12)]
    assert taxas[0] > taxas[1] > taxas[2]


def test_alvos_do_banco_por_pessoa(engine: Engine, pronto: Path) -> None:
    """O de 6 meses é o de `base_modelo`, e 3m ≥ 6m ≥ 12m vale em cada linha."""
    janelas = montar_janelas(CORTE_TESTE, date(2023, 1, 1))
    with engine.connect() as conn:
        base = variaveis.ler_base(conn, ["treino", "validacao"])
        proximas = ler_proximas(conn, janelas)
    assert len(proximas) == len(base)
    assert CORTE_TESTE not in set(proximas["corte"])
    tres, seis, doze = (rotular(base, proximas, j) for j in janelas)
    assert seis["alvo"].tolist() == base["alvo"].tolist()
    chave = ["corte", "codigo_investidor"]
    assert tres[chave].equals(seis[chave])
    assert (tres["alvo"] >= seis["alvo"]).all()
    juntas = seis.merge(doze, on=chave, suffixes=("_6", "_12"))
    assert len(juntas) == len(doze)
    assert (juntas["alvo_6"] >= juntas["alvo_12"]).all()
    assert set(doze["corte"]) == {date(2023, 12, 31), date(2024, 6, 30), date(2025, 6, 30)}
    # O corte de 2024-12-31 não serve à janela de 12 meses: a leitura para no alvo de 6.
    do_corte = proximas.loc[proximas["corte"] == date(2024, 12, 31), "proxima_compra"].dropna()
    assert date(2025, 5, 31) < do_corte.max() <= date(2025, 6, 30)


def test_proxima_compra_nos_limites_da_janela(engine_mensal: Engine) -> None:
    """Um schema vazio, com o corte de validação e o alvo de 12 meses: (2025-06-30, 2026-06-30]."""
    corte = date(2025, 6, 30)
    movimentos = [
        ("no_corte", "C", corte),
        ("dia_seguinte", "C", date(2025, 7, 1)),
        ("no_limite", "C", date(2026, 6, 30)),
        ("depois_do_limite", "C", date(2026, 7, 1)),
        ("so_vendeu", "V", date(2025, 8, 1)),
        ("vendeu_e_comprou", "V", date(2025, 8, 1)),
        ("vendeu_e_comprou", "C", date(2025, 9, 10)),
        ("vendeu_e_comprou", "C", date(2025, 10, 10)),
    ]
    with engine_mensal.connect() as conn:
        executar_sql(conn, "001_schema.sql")
        conn.execute(text("CREATE TABLE populacao (corte date, codigo_investidor text)"))
        conn.execute(
            text("INSERT INTO populacao VALUES (:corte, :codigo)"),
            [{"corte": corte, "codigo": c} for c in {m[0] for m in movimentos}],
        )
        conn.execute(
            text(
                "INSERT INTO operacoes VALUES"
                " (:codigo, :dia, 'x', 'selic', '2029-01-01', 1, 1, 1, :tipo, 'S', 'x')"
            ),
            [{"codigo": c, "tipo": t, "dia": d} for c, t, d in movimentos],
        )
        proximas = ler_proximas(conn, montar_janelas(CORTE_TESTE, date(2023, 1, 1)))
    assert dict(zip(proximas["codigo_investidor"], proximas["proxima_compra"], strict=True)) == {
        "no_corte": None,
        "dia_seguinte": date(2025, 7, 1),
        "no_limite": date(2026, 6, 30),
        "depois_do_limite": None,
        "so_vendeu": None,
        "vendeu_e_comprou": date(2025, 9, 10),
    }


def test_linhas_do_teste_nao_mudam_o_csv(
    engine: Engine, publicado: bytes, saida_avaliada: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As linhas são apagadas na transação do próprio comando, desfeita no fim."""
    original = sensibilidade.carregar_avaliado

    def apagar_antes(conn: Connection, *pastas: Path) -> object:
        for tabela in ("base_modelo", "populacao"):
            assert conn.execute(text(f"DELETE FROM {tabela} WHERE papel = 'teste'")).rowcount > 1000
        return original(conn, *pastas)

    monkeypatch.setattr(sensibilidade, "carregar_avaliado", apagar_antes)
    assert main(COMANDO) == 0
    assert (saida_avaliada / CSV).read_bytes() == publicado
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM base_modelo WHERE papel = 'teste'")) > 1000


@pytest.fixture
def comandos() -> Iterator[list[tuple[str, object]]]:
    anotados: list[tuple[str, object]] = []

    def anotar(
        conn: object, cursor: object, comando: str, parametros: object, *outros: object
    ) -> None:
        anotados.append((comando, parametros))

    event.listen(Engine, "before_cursor_execute", anotar)
    yield anotados
    event.remove(Engine, "before_cursor_execute", anotar)


def test_nenhuma_consulta_pede_o_corte_de_teste(
    saida_avaliada: Path, comandos: list[tuple[str, object]]
) -> None:
    assert main(COMANDO) == 0
    leituras = [
        p for c, p in comandos if re.search(r"(FROM|JOIN) (base_modelo|populacao|operacoes)", c)
    ]
    assert leituras == [
        {"papeis": ["treino", "validacao"]},
        {
            "cortes": [
                date(2023, 12, 31), date(2024, 6, 30), date(2024, 12, 31), date(2025, 6, 30),
            ],
            "limites": [
                date(2024, 12, 31), date(2025, 6, 30), date(2025, 6, 30), date(2026, 6, 30),
            ],
            "compra": "C",
        },
    ]  # fmt: skip


def editar_validacao(pasta: Path, editar: Callable[[pd.DataFrame], object]) -> None:
    tabela = pd.read_csv(pasta / VALIDACAO, dtype=str, keep_default_na=False)
    editar(tabela)
    tabela.to_csv(pasta / VALIDACAO, index=False, lineterminator="\n")


def deslocar_captura(delta: float) -> Callable[[pd.DataFrame], object]:
    def editar(tabela: pd.DataFrame) -> None:
        # Um boosting que não foi avaliado no teste: só esta conferência olha para ele.
        tabela.loc[5, "captura_10"] = f"{float(tabela.loc[5, 'captura_10']) + delta:.6f}"

    return editar


def trocar(coluna: str, valor: str) -> Callable[[pd.DataFrame], object]:
    def editar(tabela: pd.DataFrame) -> None:
        tabela.loc[5, coluna] = valor

    return editar


@pytest.mark.parametrize(
    "editar",
    [
        deslocar_captura(0.001),
        trocar("n", "1"),
        trocar("cortes_de_treino", "2023-12-31;2024-06-30"),
        trocar("brier", ""),
    ],
    ids=["captura", "n", "cortes_de_treino", "ausencia"],
)
def test_divergencia_da_validacao_nao_publica(
    saida_avaliada: Path,
    capsys: pytest.CaptureFixture[str],
    editar: Callable[[pd.DataFrame], object],
) -> None:
    editar_validacao(saida_avaliada, editar)
    (saida_avaliada / CSV).write_bytes(b"anterior")
    antes = foto(saida_avaliada)
    assert main(COMANDO) == 1
    erro = capsys.readouterr().err
    assert "As linhas de 6 meses não reproduzem" in erro
    assert "nada foi publicado" in erro
    assert "--nova-avaliacao" not in erro
    assert foto(saida_avaliada) == antes


def test_diferenca_dentro_da_tolerancia_e_aceita(publicado: bytes, saida_avaliada: Path) -> None:
    editar_validacao(saida_avaliada, deslocar_captura(0.00005))
    assert main(COMANDO) == 0
    assert (saida_avaliada / CSV).read_bytes() == publicado


def editar_carga(engine: Engine, **campos: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE metadados_pipeline SET conteudo = conteudo || CAST(:c AS jsonb)"),
            {"c": json.dumps(campos)},
        )


def test_carga_sem_o_alvo_de_12_meses_para_antes_de_ajustar(
    engine: Engine,
    saida_avaliada: Path,
    metadados: dict[str, dict],
    sem_ajuste: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    editar_carga(engine, fim_cobertura="2026-06-29")
    antes = foto(saida_avaliada)
    assert main(COMANDO) == 1
    erro = capsys.readouterr().err
    assert "2026-06-29" in erro
    assert "2026-06-30" in erro
    assert foto(saida_avaliada) == antes


def test_registro_incompleto_para_antes_de_ajustar(
    saida_avaliada: Path, sem_ajuste: None, capsys: pytest.CaptureFixture[str]
) -> None:
    registro = json.loads((saida_avaliada / REGISTRO).read_text(encoding="utf-8"))
    registro[-1] |= {"sha256_metricas": None, "metricas_referencia": None}
    (saida_avaliada / REGISTRO).write_text(json.dumps(registro), encoding="utf-8")
    antes = foto(saida_avaliada)
    assert main(COMANDO) == 1
    assert "avaliar-teste" in capsys.readouterr().err
    assert foto(saida_avaliada) == antes


def test_base_que_muda_durante_a_analise_nao_publica(
    engine: Engine,
    saida_avaliada: Path,
    metadados: dict[str, dict],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    original = sensibilidade.comparar_janelas

    def mudar_a_carga(*args: object) -> pd.DataFrame:
        carga = {**metadados["carga"], "pct": 11}
        editar = "UPDATE metadados_pipeline SET conteudo = CAST(:c AS jsonb) WHERE etapa = :e"
        with engine.begin() as conn:
            conn.execute(text(editar), {"c": json.dumps(carga), "e": "carga"})
            base = {**metadados["base"], "carga": carga}
            conn.execute(text(editar), {"c": json.dumps(base), "e": "base"})
        return original(*args)

    monkeypatch.setattr(sensibilidade, "comparar_janelas", mudar_a_carga)
    assert main(COMANDO) == 1
    assert "mudou durante" in capsys.readouterr().err
    assert not (saida_avaliada / CSV).exists()
