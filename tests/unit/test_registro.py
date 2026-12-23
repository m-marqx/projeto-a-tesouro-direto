"""Registro do teste único: transições, tolerância e gravação (AVA-01 a AVA-03)."""

import json
import os
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from projeto_a import avaliacao_teste
from projeto_a.avaliacao import calcular_metricas, diferencas, resumir
from projeto_a.avaliacao_teste import (
    DivergenciaReproducao,
    comparar_modelos,
    concluir_registro,
    conferir_reproducao,
    gravar_registro,
    ler_registro,
    verificar_registro,
)

A, B = "a" * 64, "b" * 64
METRICAS_CSV = (
    "modelo,metrica,valor,ic_inf,ic_sup,n_boot_validos\n"
    "recencia,pr_auc,0.700000,0.650000,0.750000,1000\n"
    "recencia,brier,0.200000,,,0\n"
)
METRICAS = [
    {"modelo": "recencia", "metrica": "pr_auc", "valor": 0.7, "ic_inf": 0.65, "ic_sup": 0.75}
    | {"n_boot_validos": 1000},
    {"modelo": "recencia", "metrica": "brier", "valor": 0.2, "ic_inf": None, "ic_sup": None}
    | {"n_boot_validos": 0},
]


def entrada(impressao: str, completa: bool = True) -> dict[str, object]:
    return {
        "data": "2026-01-01T00:00:00+00:00",
        "commit": "c" * 40,
        "impressao": impressao,
        "validacao_referencia": [],
        "metricas_referencia": METRICAS if completa else None,
        "sha256_metricas": "d" * 64 if completa else None,
    }


@pytest.mark.parametrize("completa", [True, False])
@pytest.mark.parametrize(
    ("anteriores", "nova", "esperado"),
    [
        ([], False, "primeira"),
        ([], True, "primeira"),
        ([A], False, "repetida"),
        ([B, A], False, "repetida"),
        ([A], True, "nova"),
        ([B], True, "nova"),
    ],
)
def test_situacao_depende_da_ultima_entrada(
    anteriores: list[str], nova: bool, esperado: str, completa: bool
) -> None:
    registro = [entrada(impressao, completa) for impressao in anteriores]
    original = deepcopy(registro)
    assert verificar_registro(registro, A, nova) == esperado
    assert registro == original


@pytest.mark.parametrize("completa", [True, False])
@pytest.mark.parametrize("anteriores", [[B], [A, B]])
def test_outro_contexto_e_recusado_mesmo_com_entrada_incompleta(
    anteriores: list[str], completa: bool
) -> None:
    registro = [entrada(impressao, completa) for impressao in anteriores]
    with pytest.raises(avaliacao_teste.TesteJaAvaliado, match="--nova-avaliacao"):
        verificar_registro(registro, A, nova=False)


def test_registro_ausente_e_vazio(tmp_path: Path) -> None:
    assert ler_registro(tmp_path / "nao_existe.json") == []


@pytest.mark.parametrize(
    "conteudo",
    [
        b"",
        b"{",
        b"\xff\xfe",
        b"null",
        b"{}",
        b'""',
        b"[1]",
        b'[{"impressao": "a"}]',
        json.dumps([entrada(A) | {"metricas_referencia": None}]).encode(),
    ],
)
def test_registro_ilegivel_e_recusado_e_nao_tratado_como_vazio(
    tmp_path: Path, conteudo: bytes
) -> None:
    caminho = tmp_path / "teste_registro.json"
    caminho.write_bytes(conteudo)
    with pytest.raises(avaliacao_teste.TesteJaAvaliado, match="ilegível.*git"):
        ler_registro(caminho)
    assert caminho.read_bytes() == conteudo


def test_registro_vai_para_o_disco_antes_da_troca(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    caminho = tmp_path / "reports" / "teste_registro.json"
    passos: list[str] = []
    fsync, replace = os.fsync, os.replace

    def anotar_fsync(descritor: int) -> None:
        # No fsync o conteúdo inteiro já saiu do buffer do Python, e o destino não mudou.
        parcial = caminho.with_name("teste_registro.json.part")
        assert json.loads(parcial.read_text(encoding="utf-8")) == [entrada(A)]
        assert not caminho.exists()
        passos.append("fsync")
        fsync(descritor)

    def anotar_replace(origem: Path, destino: Path) -> None:
        passos.append("replace")
        replace(origem, destino)

    monkeypatch.setattr(os, "fsync", anotar_fsync)
    monkeypatch.setattr(os, "replace", anotar_replace)
    gravar_registro(caminho, [entrada(A)])

    assert passos == ["fsync", "replace"]
    assert ler_registro(caminho) == [entrada(A)]
    assert [arquivo.name for arquivo in caminho.parent.iterdir()] == ["teste_registro.json"]


@pytest.mark.parametrize("etapa", ["fsync", "replace"])
def test_falha_ao_gravar_preserva_o_registro_anterior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, etapa: str
) -> None:
    caminho = tmp_path / "teste_registro.json"
    gravar_registro(caminho, [entrada(A)])
    antes = caminho.read_bytes()

    def falhar(*args: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr(os, etapa, falhar)
    with pytest.raises(OSError, match="disco cheio"):
        gravar_registro(caminho, [entrada(A), entrada(B)])
    assert caminho.read_bytes() == antes
    assert list(tmp_path.iterdir()) == [caminho]


REFERENCIA = {"modelo": "recencia", "n": 100, "pr_auc": 0.3, "brier": None, "zero": 0.0}


@pytest.mark.parametrize(
    "mudanca",
    [
        {},
        {"pr_auc": 0.3001},
        {"pr_auc": 0.2999},
        {"zero": 1e-4},
        {"zero": -1e-4},
    ],
)
def test_diferenca_ate_a_tolerancia_e_reproducao(mudanca: dict[str, float]) -> None:
    conferir_reproducao([REFERENCIA], [REFERENCIA | mudanca], "teste")


@pytest.mark.parametrize(
    ("mudanca", "onde"),
    [
        ({"pr_auc": 0.300101}, "pr_auc de recencia"),
        ({"pr_auc": 0.299899}, "pr_auc de recencia"),
        ({"zero": 1.01e-4}, "zero de recencia"),
        ({"n": 101}, "n de recencia"),
        ({"brier": 0.0}, "brier de recencia"),
        ({"pr_auc": None}, "pr_auc de recencia"),
        ({"modelo": "logistica"}, "modelo de logistica"),
        ({"outra": None}, "outra de recencia"),
    ],
)
def test_diferenca_maior_ou_de_estrutura_diverge_sem_mostrar_valores(
    mudanca: dict[str, object], onde: str
) -> None:
    with pytest.raises(DivergenciaReproducao) as erro:
        conferir_reproducao([REFERENCIA], [REFERENCIA | mudanca], "teste")
    mensagem = str(erro.value)
    assert f"({onde})" in mensagem
    assert "métricas de teste" in mensagem
    assert not any(caractere.isdigit() for caractere in mensagem)


def test_linha_ou_coluna_a_menos_diverge() -> None:
    sem_zero = {c: v for c, v in REFERENCIA.items() if c != "zero"}
    with pytest.raises(DivergenciaReproducao, match="zero"):
        conferir_reproducao([REFERENCIA], [sem_zero], "teste")
    for referencia, atual in (([REFERENCIA], []), ([REFERENCIA], [REFERENCIA] * 2)):
        with pytest.raises(DivergenciaReproducao, match="número de linhas"):
            conferir_reproducao(referencia, atual, "validação")


@pytest.fixture
def metricas(tmp_path: Path) -> Path:
    caminho = tmp_path / "metricas_teste.csv"
    caminho.write_text(METRICAS_CSV, encoding="utf-8", newline="")
    return caminho


def test_concluir_completa_so_a_ultima_entrada_e_uma_vez(tmp_path: Path, metricas: Path) -> None:
    caminho = tmp_path / "teste_registro.json"
    incompleta = entrada(A, completa=False)
    # A primeira ficou incompleta e assim permanece, mesmo com a mesma impressão.
    gravar_registro(caminho, [incompleta, entrada(B), incompleta])

    concluir_registro(caminho, A, metricas)

    completa = incompleta | {
        "metricas_referencia": METRICAS,
        "sha256_metricas": sha256(METRICAS_CSV.encode()).hexdigest(),
    }
    assert ler_registro(caminho) == [incompleta, entrada(B), completa]

    # Outras métricas não mudam uma entrada completa: o arquivo nem é regravado.
    antes = caminho.read_bytes(), caminho.stat().st_mtime_ns
    metricas.write_text(METRICAS_CSV.replace("0.7", "0.8"), encoding="utf-8")
    concluir_registro(caminho, A, metricas)
    assert (caminho.read_bytes(), caminho.stat().st_mtime_ns) == antes


@pytest.mark.parametrize("anteriores", [[], [B], [A, B]])
def test_concluir_nao_preenche_entrada_de_outro_contexto(
    tmp_path: Path, metricas: Path, anteriores: list[str]
) -> None:
    caminho = tmp_path / "teste_registro.json"
    gravar_registro(caminho, [entrada(impressao, completa=False) for impressao in anteriores])
    antes = caminho.read_bytes()
    with pytest.raises(avaliacao_teste.TesteJaAvaliado, match="não foi concluído"):
        concluir_registro(caminho, A, metricas)
    assert caminho.read_bytes() == antes


def test_sem_git_o_commit_e_desconhecido(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(avaliacao_teste, "RAIZ", tmp_path)  # fora de um repositório
    assert avaliacao_teste._commit() == "desconhecido"
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(avaliacao_teste, "RAIZ", Path(__file__).parents[2])
    assert avaliacao_teste._commit() == "desconhecido"


@pytest.mark.parametrize("concorrente", ["logistica", "hgb_31_0.05"])
def test_comparacao_tem_tres_pares_fixos_e_o_principal_do_concorrente(
    monkeypatch: pytest.MonkeyPatch, concorrente: str
) -> None:
    chamadas = []
    original = avaliacao_teste.paired_bootstrap

    def curto(*args: object, **opcoes: object) -> pd.DataFrame:
        chamadas.append(opcoes)
        return original(*args, n_boot=5)

    monkeypatch.setattr(avaliacao_teste, "paired_bootstrap", curto)
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 100)
    modelos = ("recencia", "logistica", "hgb_31_0.05")
    escores = {nome: rng.random(100) for nome in modelos}
    probs = {nome: escore.round(1) for nome, escore in escores.items()}  # com empates

    tabelas = comparar_modelos(y, escores, probs, concorrente)

    # Um só bootstrap, com as 1.000 reamostragens e a semente 42 do padrão.
    assert chamadas == [{}]
    assert list(tabelas) == ["metricas_teste.csv", "diferencas_teste.csv"]
    metricas, pares = tabelas.values()
    assert metricas[["modelo", "metrica"]].to_numpy().tolist() == [
        [modelo, metrica] for modelo in modelos for metrica in ("pr_auc", "roc_auc", "brier")
    ]
    assert (
        pares["par"].tolist()
        == [
            "logistica - recencia",
            "hgb_31_0.05 - recencia",
            "hgb_31_0.05 - logistica",
        ]
        * 3
    )
    # A ordem de cada modelo vem do escore, e só o Brier usa a probabilidade, também no IC.
    boot, pontual = original(y, escores, probs, n_boot=5), calcular_metricas(y, escores, probs)
    pd.testing.assert_frame_equal(metricas, resumir(boot, pontual))
    trio = [("logistica", "recencia"), ("hgb_31_0.05", "recencia"), ("hgb_31_0.05", "logistica")]
    pd.testing.assert_frame_equal(pares, diferencas(boot, pontual, trio, concorrente))
    principais = pares.loc[pares["principal"], ["par", "metrica"]].to_numpy().tolist()
    assert principais == [
        [f"{concorrente} - recencia", metrica] for metrica in ("pr_auc", "roc_auc", "brier")
    ]


def test_tolerancia_e_a_da_spec() -> None:
    assert avaliacao_teste.TOLERANCIA == 1e-4
    assert avaliacao_teste.REGISTRO == "teste_registro.json"
    # A diferença é de 0,0001, mas o ponto flutuante a dá como maior.
    conferir_reproducao([{"valor": 0.300013}], [{"valor": 0.300113}], "teste")
