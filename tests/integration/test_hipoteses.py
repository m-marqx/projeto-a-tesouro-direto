"""Comando `hipoteses`: teste por canal, coorte do Kaplan-Meier e log-rank (HIP-01 a HIP-06)."""

import csv
import math
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Connection, Engine

from projeto_a import config, cortes
from projeto_a.__main__ import main
from projeto_a.cortes import montar_cortes
from projeto_a.hipoteses import comparar_canais, ler_coorte, rodar
from projeto_a.variaveis import construir
from tests.fixtures.sintetico import Linha, empresa, investidor, operacao
from tests.integration.conftest import Preparar

pytestmark = pytest.mark.integration

INICIO = date(2023, 1, 1)
ESTATISTICAS = ("diff_pp", "ci_low_pp", "ci_high_pp", "z", "p_value", "cohen_h")
Csv = list[dict[str, str]]


def ler(caminho: Path) -> Csv:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def executar(conn: Connection, pasta: Path) -> dict[str, Csv]:
    construir(conn)
    return {caminho.stem: ler(caminho) for caminho in rodar(conn, pasta)}


# HIP-01 e HIP-03


def canais(
    homebroker: int, site: int, dia: str = "31/12/2024", misto: int = 0
) -> tuple[list[Linha], list[Linha]]:
    """Compradores em `dia`. Não voltam a comprar 30 do homebroker, 20 do site e 25 do misto."""
    operacoes, cadastro = [], []
    for canal, total, abandonos in (("H", homebroker, 30), ("S", site, 20), ("HS", misto, 25)):
        for i in range(total):
            codigo = f"{canal}{i}"
            cadastro.append(investidor(codigo))
            operacoes += [operacao(codigo, dia, canal=c) for c in canal]
            if i >= abandonos:
                operacoes.append(operacao(codigo, "31/01/2025", canal=canal[0]))
    return operacoes, cadastro


def test_canal_predominante_conta_todas_as_operacoes_do_historico(
    conn: Connection, preparar_carga: Preparar
) -> None:
    def ops(codigo: str, canais: str, dia: str = "10/08/2023") -> list[Linha]:
        # A primeira é compra; as outras alternam os demais tipos.
        tipos = "C" + "VRD" * 2
        return [
            operacao(codigo, dia, tipo=tipo, canal=canal)
            for tipo, canal in zip(tipos, canais, strict=False)
        ]

    preparar_carga(
        [
            *ops("tres_h_um_s", "SHHH"),
            *ops("dois_e_dois", "HSHS"),
            *ops("um_h_dois_s", "HSS"),
            # Fora do histórico, dos dois lados: não desempata.
            *ops("dois_e_dois", "HH", "31/12/2022"),
            *ops("dois_e_dois", "SSS", "01/01/2024"),
        ],
        [investidor(c) for c in ("tres_h_um_s", "dois_e_dois", "um_h_dois_s")],
    )
    construir(conn)
    linha = comparar_canais(conn)[0]
    assert linha["corte"] == date(2023, 12, 31)
    assert (linha["n_homebroker"], linha["n_misto"], linha["n_site"]) == (1, 1, 1)
    # Só o caso 3 H e 1 S muda de grupo se apenas compras contarem (a compra dele é no site).
    preparar_carga(ops("tres_h_um_s", "SHHH"), [investidor("tres_h_um_s")])
    construir(conn)
    linha = comparar_canais(conn)[0]
    assert (linha["n_homebroker"], linha["n_misto"], linha["n_site"]) == (1, 0, 0)


def test_csv_de_canal_com_o_caso_conhecido_no_ultimo_treino(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    preparar_carga(*canais(100, 100))
    linhas = executar(conn, tmp_path)["hipotese_canal"]
    assert [(linha["corte"], linha["principal"]) for linha in linhas] == [
        ("2023-12-31", "False"),
        ("2024-06-30", "False"),
        ("2024-12-31", "True"),
    ]
    assert linhas[2] == {
        "corte": "2024-12-31",
        "principal": "True",
        "n_homebroker": "100",
        "n_site": "100",
        "n_misto": "0",
        "suprimido_homebroker": "False",
        "suprimido_site": "False",
        "taxa_homebroker": "0.3",
        "taxa_site": "0.2",
        "diff_pp": "10.0",
        "ci_low_pp": "-1.922",
        "ci_high_pp": "21.922",
        "z": "1.633",
        "p_value": "0.1025",
        "cohen_h": "0.232",
    }


@pytest.mark.parametrize(
    ("homebroker", "site", "misto", "taxas"),
    [
        (0, 100, 0, ("", "0.2")),
        (100, 0, 0, ("0.3", "")),
        # Sem taxa ficam 100 ou mais ao todo: o canal grande mantém a sua (AD-014).
        (99, 100, 1, ("", "0.2")),
        (100, 60, 40, ("0.3", "")),
        # De 1 a 99 sem taxa: a do canal grande daria a deles por subtração.
        (99, 100, 0, ("", "")),
        (100, 99, 0, ("", "")),
        (100, 1, 0, ("", "")),
        (100, 59, 40, ("", "")),
        (300, 200, 40, ("", "")),
        (300, 200, 1, ("", "")),
        (300, 200, 99, ("", "")),
    ],
)
def test_canal_ou_resto_pequeno_suprime_taxas_e_comparacao(
    conn: Connection,
    preparar_carga: Preparar,
    tmp_path: Path,
    homebroker: int,
    site: int,
    misto: int,
    taxas: tuple[str, str],
) -> None:
    preparar_carga(*canais(homebroker, site, misto=misto))
    linha = executar(conn, tmp_path)["hipotese_canal"][2]
    contagens = [linha[f"n_{canal}"] for canal in ("homebroker", "site", "misto")]
    assert contagens == [str(homebroker), str(site), str(misto)]
    assert (linha["taxa_homebroker"], linha["taxa_site"]) == taxas
    marcas = (linha["suprimido_homebroker"], linha["suprimido_site"])
    assert marcas == tuple(str(taxa == "") for taxa in taxas)
    assert [linha[c] for c in ESTATISTICAS] == [""] * 6


def test_misto_com_100_nao_muda_a_comparacao(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    preparar_carga(*canais(300, 200, misto=100))
    linha = executar(conn, tmp_path)["hipotese_canal"][2]
    assert (linha["taxa_homebroker"], linha["taxa_site"]) == ("0.1", "0.1")
    assert (linha["suprimido_homebroker"], linha["suprimido_site"]) == ("False", "False")
    assert linha["diff_pp"] == "0.0"


def test_so_o_corte_com_resto_pequeno_perde_as_taxas(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    # Os mistos compram só no último treino; os outros, em 2024-11 e em 2025-05.
    antes, _ = canais(120, 110, dia="30/06/2024")
    depois, com_mistos = canais(120, 110, misto=40)
    preparar_carga(antes + depois, com_mistos)
    linhas = executar(conn, tmp_path)["hipotese_canal"]
    assert [linha["n_misto"] for linha in linhas] == ["0", "0", "40"]
    assert all(linhas[1][c] for c in ("taxa_homebroker", "taxa_site", *ESTATISTICAS))
    assert not any(linhas[2][c] for c in ("taxa_homebroker", "taxa_site", *ESTATISTICAS))


def test_todos_mistos_gravam_a_linha_sem_estatisticas(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    preparar_carga([operacao("a", "31/12/2024", canal=canal) for canal in "HS"], [investidor("a")])
    linha = executar(conn, tmp_path)["hipotese_canal"][2]
    assert (linha["n_homebroker"], linha["n_site"], linha["n_misto"]) == ("0", "0", "1")
    assert [linha[c] for c in ("taxa_homebroker", "taxa_site", *ESTATISTICAS)] == [""] * 8


def test_compras_depois_da_validacao_nao_mudam_nenhum_csv(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    operacoes, cadastro = canais(100, 100)
    novos = [investidor(f"n{i}", "01/01/2024") for i in range(100)]
    compras = [operacao(linha[0], "10/01/2024") for linha in novos]
    depois = [operacao(linha[0], "01/07/2025") for linha in [*novos, *cadastro]]
    saidas = []
    for i, extras in enumerate(([], depois)):
        preparar_carga([*operacoes, *compras, *extras], [*cadastro, *novos])
        saidas.append(executar(conn, tmp_path / str(i)))
        conn.commit()
    assert saidas[0] == saidas[1]
    assert saidas[0]["km_sobrevivencia"]


# HIP-04


def coorte(conn: Connection) -> dict[str, tuple[str, int, int]]:
    linhas = ler_coorte(conn, INICIO).itertuples(index=False, name=None)
    return {codigo: tuple(resto) for codigo, *resto in linhas}


def test_quem_entra_na_coorte(conn: Connection, preparar_carga: Preparar) -> None:
    dentro = {
        "adesao_no_inicio": [investidor("adesao_no_inicio", "01/01/2023")],
        "duas_instituicoes": [
            investidor("duas_instituicoes", "10/02/2023"),
            investidor("duas_instituicoes", "10/09/2023"),
        ],
    }
    fora = {
        "adesao_antiga": [
            investidor("adesao_antiga", "31/12/2022"),
            investidor("adesao_antiga", "10/09/2023"),
        ],
        "adesao_nao_informada": [
            investidor("adesao_nao_informada", "01/01/1900"),
            investidor("adesao_nao_informada", "10/09/2023"),
        ],
        "pj": [investidor("pj", "10/09/2023"), empresa("pj")],
        "sem_cadastro": [],
    }
    operacoes = [operacao(codigo, "10/10/2023") for codigo in (*dentro, *fora)]
    operacoes += [
        operacao("primeira_no_fim", "31/12/2024"),
        operacao("primeira_depois", "01/01/2025"),
        operacao("so_vendeu", "10/10/2023", tipo="V"),
        # Uma compra anterior à cobertura é a primeira de fato.
        operacao("comprou_antes", "31/12/2022"),
        operacao("comprou_antes", "10/10/2023"),
        operacao("primeiro_dia", "01/01/2023"),
    ]
    outros = ("primeira_no_fim", "primeira_depois", "so_vendeu", "comprou_antes", "primeiro_dia")
    preparar_carga(
        operacoes,
        [
            *sum((*dentro.values(), *fora.values()), []),
            *(investidor(codigo, "01/01/2023") for codigo in outros),
        ],
    )
    assert set(coorte(conn)) == {*dentro, "primeira_no_fim", "primeiro_dia"}


def test_grupo_duracao_e_evento(conn: Connection, preparar_carga: Preparar) -> None:
    compras = {
        # Duas linhas no primeiro dia e nenhuma compra depois: censura em 2025-06-30.
        "mesmo_dia": [("10/08/2023", "Tesouro Selic")] * 2,
        "voltou": [
            ("10/08/2023", "Tesouro Selic"),
            ("09/09/2023", "Tesouro IPCA+"),
            ("10/10/2023", "Tesouro Selic"),
        ],
        "dia_seguinte": [("10/08/2023", "Tesouro IPCA+"), ("11/08/2023", "Tesouro IPCA+")],
        "no_limite": [("10/08/2023", "Tesouro Prefixado"), ("30/06/2025", "Tesouro Prefixado")],
        "apos_limite": [("10/08/2023", "Tesouro RendA+"), ("01/07/2025", "Tesouro RendA+")],
        "duas_familias": [("10/08/2023", "Tesouro Selic"), ("10/08/2023", "Tesouro IPCA+")],
        # Dois títulos da mesma família não são `multiplos`.
        "dois_titulos": [
            ("10/08/2023", "Tesouro IPCA+"),
            ("10/08/2023", "Tesouro IPCA+ com Juros Semestrais"),
        ],
    }
    operacoes = [
        operacao(codigo, dia, titulo) for codigo, ops in compras.items() for dia, titulo in ops
    ]
    operacoes.append(operacao("mesmo_dia", "10/09/2023", tipo="V"))  # venda não é evento
    preparar_carga(operacoes, [investidor(codigo, "05/08/2023") for codigo in compras])
    assert coorte(conn) == {
        "mesmo_dia": ("selic", 690, 0),
        "voltou": ("selic", 30, 1),
        "dia_seguinte": ("ipca", 1, 1),
        "no_limite": ("prefixado", 690, 1),
        "apos_limite": ("ntnb1", 690, 0),
        "duas_familias": ("multiplos", 690, 0),
        "dois_titulos": ("ipca", 690, 0),
    }


def test_calendario_recuado_pela_cli(
    engine: Engine,
    preparar_carga: Preparar,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(cortes, "CORTES", montar_cortes(date(2026, 4, 30)))
    preparar_carga(
        [
            operacao("no_fim", "30/04/2025"),
            operacao("no_fim", "31/10/2025"),
            operacao("depois_do_fim", "01/05/2025"),
            operacao("novembro", "30/04/2025"),
            operacao("novembro", "01/11/2025"),
        ],
        [investidor(c, "10/02/2025") for c in ("no_fim", "depois_do_fim", "novembro")],
        fim_cobertura="2026-10-31",
    )
    assert main(["variaveis"]) == 0
    capsys.readouterr()
    assert main(["hipoteses"]) == 0
    nomes = ("hipotese_canal.csv", "km_sobrevivencia.csv", "km_logrank.csv")
    assert capsys.readouterr().out.splitlines() == [str(tmp_path / nome) for nome in nomes]
    assert [(li["corte"], li["principal"]) for li in ler(tmp_path / "hipotese_canal.csv")] == [
        ("2024-04-30", "False"),
        ("2024-10-31", "False"),
        ("2025-04-30", "True"),
    ]
    with engine.connect() as conn:
        assert coorte(conn) == {
            "no_fim": ("prefixado", 184, 1),
            "novembro": ("prefixado", 184, 0),
        }


# HIP-05 e HIP-06


def novos(grupos: dict[str, tuple[int, int]]) -> tuple[list[Linha], list[Linha]]:
    """Por título, (investidores, quantos voltam a comprar 30 dias depois da primeira compra)."""
    operacoes, cadastro = [], []
    for titulo, (total, voltam) in grupos.items():
        for i in range(total):
            codigo = f"{titulo}-{i}"
            cadastro.append(investidor(codigo, "05/08/2023"))
            operacoes.append(operacao(codigo, "10/08/2023", titulo))
            if i < voltam:
                operacoes.append(operacao(codigo, "09/09/2023", titulo))
    return operacoes, cadastro


def test_sobrevivencia_e_logrank_calculados_a_mao(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    preparar_carga(*novos({"Tesouro Selic": (100, 50), "Tesouro IPCA+": (100, 0)}))
    saida = executar(conn, tmp_path)
    km = saida["km_sobrevivencia"]
    assert [(li["grupo"], li["tempo_dias"], li["em_risco"]) for li in km] == [
        *(("ipca", t, "100") for t in ("30", "90", "180", "365")),
        ("selic", "30", "100"),
        *(("selic", t, "50") for t in ("90", "180", "365")),
    ]
    # S = 0,5 com IC de Greenwood exponencial: 0,5^exp(±1,96 · 0,1/ln 2).
    assert km[4] == {
        "grupo": "selic",
        "suprimido": "False",
        "n_investidores": "100",
        "tempo_dias": "30",
        "sobrevivencia": "0.5",
        "ic_inferior": "0.3987",
        "ic_superior": "0.5931",
        "em_risco": "100",
    }
    # Em t = 30: 50 eventos em 200, esperados 25, variância 12,5 · 150/199.
    estatistica = 625 * 199 / 1875
    [teste] = saida["km_logrank"]
    assert teste["n_grupos_elegiveis"] == "2"
    assert teste["estatistica"] == f"{estatistica:.4f}"
    assert teste["graus_liberdade"] == "1"
    # O p minúsculo não é arredondado para zero.
    assert float(teste["p_valor"]) == pytest.approx(
        math.erfc(math.sqrt(estatistica / 2)), rel=1e-3, abs=0
    )


def test_coorte_comeca_no_inicio_de_cobertura_registrado_na_carga(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    operacoes, cadastro = novos({"Tesouro Selic": (100, 50)})
    antigos = [investidor(linha[0], "15/12/2022") for linha in cadastro]
    for inicio, elegiveis in (("2022-12-15", "1"), ("2022-12-16", "0")):
        preparar_carga(operacoes, antigos, inicio_cobertura=inicio)
        [teste] = executar(conn, tmp_path)["km_logrank"]
        assert teste["n_grupos_elegiveis"] == elegiveis
        conn.commit()


@pytest.mark.parametrize("raros", [99, 100])
def test_grupos_raros_viram_outros_e_so_entram_com_100(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path, raros: int
) -> None:
    grupos = {"Tesouro Selic": (100, 50), "Tesouro IPCA+": (100, 20)}
    grupos |= {"Tesouro Prefixado": (60, 60), "Tesouro RendA+": (raros - 60, 0)}
    preparar_carga(*novos(grupos))
    saida = executar(conn, tmp_path)
    por_grupo: dict[str, Csv] = {}
    for linha in saida["km_sobrevivencia"]:
        por_grupo.setdefault(linha["grupo"], []).append(linha)
    assert set(por_grupo) == {"ipca", "selic", "outros"}
    assert len(por_grupo["ipca"]) == len(por_grupo["selic"]) == 4
    [teste] = saida["km_logrank"]
    if raros == 99:
        assert por_grupo["outros"] == [
            {
                "grupo": "outros",
                "suprimido": "True",
                **dict.fromkeys(
                    ("n_investidores", "tempo_dias", "sobrevivencia", "ic_inferior"), ""
                ),
                **dict.fromkeys(("ic_superior", "em_risco"), ""),
            }
        ]
        assert (teste["n_grupos_elegiveis"], teste["graus_liberdade"]) == ("2", "1")
    else:
        assert [li["sobrevivencia"] for li in por_grupo["outros"]] == ["0.4"] * 4
        assert {li["n_investidores"] for li in por_grupo["outros"]} == {"100"}
        assert (teste["n_grupos_elegiveis"], teste["graus_liberdade"]) == ("3", "2")


def test_logrank_ignora_o_grupo_suprimido(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    grupos = {"Tesouro Selic": (100, 50), "Tesouro IPCA+": (100, 20)}
    testes = []
    for i, extra in enumerate(({}, {"Tesouro Prefixado": (99, 99)})):
        preparar_carga(*novos(grupos | extra))
        testes.append(executar(conn, tmp_path / str(i))["km_logrank"])
        conn.commit()
    assert testes[0] == testes[1]


@pytest.mark.parametrize(("investidores", "elegiveis"), [(100, "1"), (99, "0"), (0, "0")])
def test_menos_de_dois_grupos_elegiveis_deixa_o_logrank_vazio(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path, investidores: int, elegiveis: str
) -> None:
    operacoes, cadastro = novos({"Tesouro Selic": (investidores, 10)})
    # Um investidor antigo, fora da coorte, para a carga nunca ficar vazia.
    preparar_carga(
        [*operacoes, operacao("antigo", "10/08/2023")], [*cadastro, investidor("antigo")]
    )
    saida = executar(conn, tmp_path)
    assert saida["km_logrank"] == [
        {
            "n_grupos_elegiveis": elegiveis,
            "estatistica": "",
            "graus_liberdade": "",
            "p_valor": "",
        }
    ]
    grupos = [(li["grupo"], li["suprimido"]) for li in saida["km_sobrevivencia"]]
    assert grupos == {100: [("selic", "False")] * 4, 99: [("outros", "True")], 0: []}[investidores]
    assert (tmp_path / "km_sobrevivencia.csv").read_text().startswith("grupo,suprimido,")


# Cadeia de versões


def test_sem_base_atual_sai_com_1_sem_gravar(
    preparar_carga: Preparar,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "reports")
    assert main(["hipoteses"]) == 1
    assert "python -m projeto_a carregar" in capsys.readouterr().err
    preparar_carga([operacao("a", "31/12/2024")], [investidor("a")])
    assert main(["hipoteses"]) == 1
    assert "python -m projeto_a variaveis" in capsys.readouterr().err
    assert not (tmp_path / "reports").exists()
