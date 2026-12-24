"""Corte mensal, pontuação e identidade: funções puras (OPC-05 e OPC-06)."""

from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.base import BaseEstimator

from projeto_a import variaveis
from projeto_a.amostra import bucket
from projeto_a.congelado import Avaliado
from projeto_a.cortes import CORTES, Corte
from projeto_a.db import SQL_DIR
from projeto_a.download import ItemManifest
from projeto_a.mensal import corte_mensal, identidade, pontuar
from projeto_a.modelos import Recencia
from projeto_a.variaveis import CATEGORICAS, FEATURES, LeakageError


@pytest.mark.parametrize(
    ("hoje", "corte"),
    [
        (date(2026, 12, 23), date(2026, 11, 30)),
        (date(2027, 1, 15), date(2026, 12, 31)),
        (date(2027, 2, 10), date(2027, 1, 31)),
        (date(2028, 3, 10), date(2028, 2, 29)),
        (date(2027, 1, 31), date(2026, 12, 31)),
        (date(2027, 2, 1), date(2027, 1, 31)),
    ],
    ids=str,
)
def test_corte_e_o_ultimo_dia_do_mes_anterior(hoje: date, corte: date) -> None:
    assert corte_mensal(hoje, 12).data == corte


@pytest.mark.parametrize(
    ("m", "inicio_vencimentos"), [(12, date(2025, 11, 30)), (17, date(2025, 6, 30))]
)
def test_janelas_do_corte_mensal(m: int, inicio_vencimentos: date) -> None:
    assert corte_mensal(date(2026, 12, 23), m) == Corte(
        data=date(2026, 11, 30),
        papel="teste",
        inicio_3m=date(2026, 8, 31),
        inicio_6m=date(2026, 5, 31),
        inicio_12m=date(2025, 11, 30),
        inicio_vencimentos=inicio_vencimentos,
        meses_historico_vencimentos=m,
        fim_alvo=date(2027, 5, 31),
    )


def test_corte_mensal_no_corte_de_teste_e_o_do_experimento() -> None:
    assert corte_mensal(date(2026, 1, 10), 12) == CORTES[-1]


# T8: pontuação


class Fixo(BaseEstimator):
    """Probabilidade igual a `escala` vezes `prop_homebroker_12m`."""

    def __init__(self, escala: float = 1.0) -> None:
        self.escala = escala

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        assert list(X.columns) == list(FEATURES)
        positiva = self.escala * X["prop_homebroker_12m"].to_numpy()
        return np.column_stack([1 - positiva, positiva])


def montar_base(escore: np.ndarray, dias: np.ndarray | None = None) -> pd.DataFrame:
    """Uma linha por escore, com `alvo` todo nulo como no corte mensal."""
    n = len(escore)
    base = pd.DataFrame({c: ["x"] * n if c in CATEGORICAS else [0.0] * n for c in FEATURES})
    return base.assign(
        corte=date(2026, 11, 30),
        papel="teste",
        codigo_investidor=[f"{i:05d}" for i in range(n)],
        alvo=None,
        prop_homebroker_12m=escore,
        dias_desde_ultima_compra=np.zeros(n) if dias is None else dias,
    )


def congelar(modelo: BaseEstimator, calibrado: BaseEstimator | None = None) -> Avaliado:
    outro = Fixo(0.0)
    modelos = {"outro": outro, "escolhido": modelo}
    return Avaliado({}, {"escolhido": "escolhido"}, "f" * 64, modelos, calibrado)


def test_probabilidade_vem_do_calibrador_quando_ele_existe() -> None:
    base = montar_base(np.linspace(0, 1, 50))
    sem = pontuar(base, congelar(Fixo()))
    com = pontuar(base, congelar(Fixo(), Fixo(0.5)))
    assert list(sem.columns) == ["codigo_investidor", "corte", "probabilidade", "decil"]
    np.testing.assert_array_equal(sem["probabilidade"], np.linspace(0, 1, 50))
    np.testing.assert_array_equal(com["probabilidade"], 0.5 * np.linspace(0, 1, 50))
    pd.testing.assert_series_equal(com["decil"], sem["decil"])


def test_ordem_do_decil_e_a_do_modelo_sem_calibrador() -> None:
    """Um calibrador que achata tudo em 0 não pode decidir a ordem."""
    base = montar_base(np.linspace(0, 1, 50))
    risco = pontuar(base, congelar(Fixo(), Fixo(0.0)))
    assert (risco["probabilidade"] == 0).all()
    assert risco["decil"].tolist() == [d for d in range(1, 11) for _ in range(5)]


@pytest.mark.parametrize(("n", "tamanhos"), [(1000, {100}), (1005, {100, 101})])
def test_decil_10_tem_os_maiores_riscos(n: int, tamanhos: set[int]) -> None:
    escore = np.random.default_rng(42).permutation(n) / n
    risco = pontuar(montar_base(escore), congelar(Fixo()))
    grupos = risco.groupby("decil")["probabilidade"].agg(["size", "min", "max"])
    assert grupos.index.tolist() == list(range(1, 11))
    assert set(grupos["size"]) == tamanhos
    assert grupos["size"].sum() == n
    assert grupos.loc[10, "max"] == (n - 1) / n
    assert (grupos["min"].to_numpy()[1:] > grupos["max"].to_numpy()[:-1]).all()


def test_empate_vai_para_o_menor_bucket_em_qualquer_ordem_de_entrada() -> None:
    base = montar_base(np.full(200, 0.5))
    risco = pontuar(base, congelar(Fixo()))
    # Na captura, o empate contata primeiro o menor bucket: ele fica no decil de maior risco.
    buckets = risco["codigo_investidor"].map(bucket)
    assert set(risco.loc[buckets.nsmallest(20).index, "decil"]) == {10}
    embaralhada = base.sample(frac=1, random_state=42)
    assert embaralhada["codigo_investidor"].tolist() != base["codigo_investidor"].tolist()
    pd.testing.assert_frame_equal(pontuar(embaralhada, congelar(Fixo())), risco)


def test_recencia_ordena_pelos_dias_e_nao_pela_isotonica() -> None:
    dias = np.random.default_rng(42).permutation(100).astype(float)
    base = montar_base(np.zeros(100), dias)
    # Alvo sem relação com os dias: a isotônica dá a mesma probabilidade a todos.
    recencia = Recencia().fit(base, np.where(dias % 2 == 0, 1, 0))
    risco = pontuar(base, congelar(recencia))
    assert risco["probabilidade"].nunique() < 5
    assert risco["decil"].tolist() == [int(d // 10) + 1 for d in dias]


def test_variavel_proibida_para_antes_de_pontuar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variaveis, "FEATURES", (*FEATURES, "genero"))
    # Sem modelos: pontuar antes de checar daria outro erro.
    with pytest.raises(LeakageError, match="genero"):
        pontuar(pd.DataFrame(), Avaliado({}, {}, "", {}, None))


# T9: identidade do lote

CORTE = corte_mensal(date(2026, 12, 23), 12)
CONTEXTO = {"amostra": {"pct": 10, "sal": "sal"}}
ORIGEM = Avaliado({}, CONTEXTO, "a" * 64, {}, None)
MANIFESTO = [
    ItemManifest("operacoes", "id-2", "de 2026", "http://x/2.zip", 20, "2026-12-05", "2" * 64),
    ItemManifest("cadastro", "id-1", "de 2025", "http://x/1.zip", 10, "2026-12-05", "1" * 64),
]


def test_identidade_ignora_a_ordem_e_a_data_do_manifesto() -> None:
    esperada = identidade(MANIFESTO, CORTE, ORIGEM)
    assert set(esperada) == {"dados", "corte", "amostra", "versao_mensal", "impressao"}
    assert esperada["dados"] == [["cadastro", "id-1", "1" * 64], ["operacoes", "id-2", "2" * 64]]
    assert esperada["corte"] == "2026-11-30"
    assert esperada["amostra"] == {"pct": 10, "sal": "sal"}
    assert esperada["impressao"] == "a" * 64
    assert identidade(MANIFESTO[::-1], CORTE, ORIGEM) == esperada
    outra_data = [replace(item, last_modified="2027-01-05") for item in MANIFESTO]
    assert identidade(outra_data, CORTE, ORIGEM) == esperada


def test_identidade_muda_com_os_dados_o_corte_a_amostra_e_o_modelo() -> None:
    outro_corte = corte_mensal(date(2027, 1, 10), 12)
    outra_amostra = ORIGEM._replace(contexto={"amostra": {"pct": 20, "sal": "sal"}})
    identidades = [
        identidade(MANIFESTO, CORTE, ORIGEM),
        identidade([MANIFESTO[0], replace(MANIFESTO[1], sha256="3" * 64)], CORTE, ORIGEM),
        identidade(MANIFESTO, outro_corte, ORIGEM),
        identidade(MANIFESTO, CORTE, outra_amostra),
        identidade(MANIFESTO, CORTE, ORIGEM._replace(impressao="b" * 64)),
    ]
    assert all(a != b for i, a in enumerate(identidades) for b in identidades[:i])


@pytest.mark.parametrize(
    ("arquivo", "muda"),
    [
        ("src/projeto_a/mensal.py", True),
        ("src/projeto_a/congelado.py", True),
        ("src/projeto_a/download.py", True),
        ("sql/300_populacao_mensal.sql", True),
        ("sql/310_risco_atual.sql", True),
        ("src/projeto_a/sensibilidade.py", False),
        ("src/projeto_a/__main__.py", False),
        ("sql/200_proxima_compra.sql", False),
    ],
)
def test_identidade_muda_com_o_codigo_mensal(copia: Path, arquivo: str, muda: bool) -> None:
    antes = identidade(MANIFESTO, CORTE, ORIGEM)
    with (copia / arquivo).open("ab") as saida:
        saida.write(b"\n")
    depois = identidade(MANIFESTO, CORTE, ORIGEM)
    assert (depois["versao_mensal"] != antes["versao_mensal"]) == muda
    assert depois | {"versao_mensal": ""} == antes | {"versao_mensal": ""}


# T11: agenda


def test_agenda_so_chama_o_recalculo() -> None:
    conteudo = (SQL_DIR / "900_agenda.sql").read_text(encoding="utf-8")
    linhas = [linha for linha in conteudo.splitlines() if not linha.startswith("--")]
    assert linhas == [
        "SELECT cron.schedule('projeto-a-recalculo-mensal', '0 9 10 * *',"
        " 'CALL mensal.recalcular_variaveis()');"
    ]
    assert "risco_atual" not in conteudo
    assert "ultimo_lote_aplicado" not in conteudo
