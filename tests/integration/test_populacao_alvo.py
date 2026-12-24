"""População, alvo e `populacao_cortes.csv` (ALV-01 a ALV-03)."""

import csv
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import Connection, text

from projeto_a.cortes import gravar_cortes
from projeto_a.variaveis import (
    completar_populacao_teste,
    criar_tabelas,
    gravar_csv,
    gravar_populacao,
)
from tests.fixtures.sintetico import Linha, cenario_populacao, empresa, investidor, operacao
from tests.integration.conftest import Preparar

pytestmark = pytest.mark.integration

CORTE = date(2023, 12, 31)


def construir(conn: Connection) -> None:
    gravar_cortes(conn)
    criar_tabelas(conn)


def populacao(conn: Connection, corte: date = CORTE) -> dict[str, int]:
    linhas = conn.execute(
        text("SELECT codigo_investidor, alvo FROM populacao WHERE corte = :c"), {"c": corte}
    ).all()
    assert len(linhas) == len({codigo for codigo, _ in linhas})
    return dict(linhas)


def relatorio(conn: Connection, caminho: Path) -> dict[str, dict[str, str]]:
    gravar_populacao(conn, caminho)
    return ler(caminho)


def ler(caminho: Path) -> dict[str, dict[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return {linha.pop("corte"): linha for linha in csv.DictReader(arquivo)}


def test_seis_investidores_da_spec(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path
) -> None:
    preparar_carga(*cenario_populacao())
    construir(conn)
    assert populacao(conn) == {
        "no_corte": 1,
        "dia_seguinte": 0,
        "fim_do_alvo": 0,
        "depois_do_alvo": 1,
    }
    linhas = relatorio(conn, tmp_path / "saida" / "populacao_cortes.csv")
    assert [(corte, linha["papel"]) for corte, linha in linhas.items()] == [
        ("2023-12-31", "treino"),
        ("2024-06-30", "treino"),
        ("2024-12-31", "treino"),
        ("2025-06-30", "validacao"),
        ("2025-12-31", "teste"),
    ]
    assert linhas["2023-12-31"] == {
        "papel": "treino",
        "estado_alvo": "disponivel",
        "n_populacao": "4",
        "suprimido_pf": "True",
        "abandonos": "",
        "taxa_abandono": "",
        "n_pj": "1",
        "n_sem_cadastro": "1",
        "suprimido_sem_cadastro": "True",
        "taxa_abandono_sem_cadastro": "",
    }


def test_historico_tem_inicio_exclusivo_e_so_conta_compras(
    conn: Connection, preparar_carga: Preparar
) -> None:
    preparar_carga(
        [
            operacao("no_inicio", "31/12/2022"),
            operacao("um_dia_depois", "01/01/2023"),
            operacao("depois_do_corte", "01/01/2024"),
            operacao("compra_zero", "10/08/2023", valor_operacao="0,00"),
            operacao("compra_negativa", "10/08/2023", valor_operacao="-5,00"),
            # Só a compra conta, nem na população nem no alvo.
            *(operacao(f"so_{tipo}", "10/08/2023", tipo=tipo) for tipo in "VRD"),
            operacao("saiu", "10/08/2023"),
            *(operacao("saiu", "10/02/2024", tipo=tipo) for tipo in "VRD"),
            # Duas compras e duas instituições: uma linha só.
            operacao("repetido", "10/08/2023"),
            operacao("repetido", "11/08/2023"),
            operacao("repetido", "10/02/2024", valor_operacao="-1,00"),
        ],
        [
            investidor(codigo, adesao)
            for codigo in (
                "no_inicio", "um_dia_depois", "depois_do_corte", "compra_zero", "compra_negativa",
                "so_V", "so_R", "so_D", "saiu", "repetido",
            )
            for adesao in ("10/02/2020", "11/02/2020")
        ],
    )  # fmt: skip
    construir(conn)
    assert populacao(conn) == {
        "um_dia_depois": 1,
        "compra_zero": 1,
        "compra_negativa": 1,
        "saiu": 1,
        "repetido": 0,
    }


def grupos(n_pf: int, n_sem_cadastro: int, corte: str) -> tuple[list[Linha], list[Linha]]:
    """Compradores no corte. Voltam a comprar 60 dos `pf` e 30 dos sem cadastro."""
    pf = [f"pf{i}" for i in range(n_pf)]
    sem_cadastro = [f"sc{i}" for i in range(n_sem_cadastro)]
    operacoes = [operacao(c, corte) for c in (*pf, *sem_cadastro, "pj1", "pj2")]
    dia_seguinte = {"31/12/2023": "01/01/2024", "30/06/2025": "01/07/2025"}
    volta = dia_seguinte.get(corte, "01/01/2026")
    operacoes += [operacao(c, volta) for c in (*pf[:60], *sem_cadastro[:30])]
    return operacoes, [*(investidor(c) for c in pf), empresa("pj1"), empresa("pj2")]


@pytest.mark.parametrize(
    ("corte", "papel"), [("31/12/2023", "treino"), ("30/06/2025", "validacao")]
)
@pytest.mark.parametrize(("n_pf", "n_sem_cadastro"), [(99, 100), (100, 99)])
def test_metricas_so_a_partir_de_100_investidores_em_cada_grupo(
    conn: Connection,
    preparar_carga: Preparar,
    tmp_path: Path,
    corte: str,
    papel: str,
    n_pf: int,
    n_sem_cadastro: int,
) -> None:
    preparar_carga(*grupos(n_pf, n_sem_cadastro, corte))
    construir(conn)
    dia, mes, ano = corte.split("/")
    linha = relatorio(conn, tmp_path / "p.csv")[f"{ano}-{mes}-{dia}"]
    assert linha == {
        "papel": papel,
        "estado_alvo": "disponivel",
        "n_populacao": str(n_pf),
        "suprimido_pf": str(n_pf == 99),
        "abandonos": "40" if n_pf == 100 else "",
        "taxa_abandono": "0.4" if n_pf == 100 else "",
        "n_pj": "2",
        "n_sem_cadastro": str(n_sem_cadastro),
        "suprimido_sem_cadastro": str(n_sem_cadastro == 99),
        "taxa_abandono_sem_cadastro": "0.7" if n_sem_cadastro == 100 else "",
    }


def test_alvo_do_teste_nao_aparece_no_csv_nem_no_log(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    operacoes, cadastro = grupos(150, 120, "31/12/2025")
    ate_o_corte = [linha for linha in operacoes if linha[1] == "31/12/2025"]
    saidas = []
    for versao, linhas in enumerate((operacoes, ate_o_corte)):
        preparar_carga(linhas, cadastro)
        caplog.clear()
        construir(conn)
        caminho = tmp_path / f"{versao}.csv"
        assert relatorio(conn, caminho)["2025-12-31"] == {
            "papel": "teste",
            "estado_alvo": "pendente",
            "n_populacao": "150",
            "suprimido_pf": "False",
            "abandonos": "",
            "taxa_abandono": "",
            "n_pj": "2",
            "n_sem_cadastro": "120",
            "suprimido_sem_cadastro": "False",
            "taxa_abandono_sem_cadastro": "",
        }
        mensagens = [r.getMessage().rsplit(",", 1)[0] for r in caplog.records]  # sem o tempo
        saidas.append((caminho.read_bytes(), mensagens))
        conn.commit()
    assert saidas[0] == saidas[1]
    assert "populacao: 150 linhas" in saidas[0][1]


@pytest.mark.parametrize(("n_pf", "n_sem_cadastro"), [(99, 100), (100, 99)])
def test_completar_troca_so_a_linha_de_teste_com_as_mesmas_supressoes(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path, n_pf: int, n_sem_cadastro: int
) -> None:
    preparar_carga(*grupos(n_pf, n_sem_cadastro, "31/12/2025"))
    construir(conn)
    caminho = tmp_path / "p.csv"
    antes = relatorio(conn, caminho)
    pontuacao = pd.DataFrame({"alvo": [0] * 60 + [1] * (n_pf - 60)})

    completar_populacao_teste(conn, pontuacao, caminho)

    depois = ler(caminho)
    teste = depois.pop("2025-12-31")
    assert antes.pop("2025-12-31")["estado_alvo"] == "pendente"
    assert depois == antes
    assert teste == {
        "papel": "teste",
        "estado_alvo": "avaliado",
        "n_populacao": str(n_pf),
        "suprimido_pf": str(n_pf == 99),
        "abandonos": "40" if n_pf == 100 else "",
        "taxa_abandono": "0.4" if n_pf == 100 else "",
        "n_pj": "2",
        "n_sem_cadastro": str(n_sem_cadastro),
        "suprimido_sem_cadastro": str(n_sem_cadastro == 99),
        "taxa_abandono_sem_cadastro": "0.7" if n_sem_cadastro == 100 else "",
    }


@pytest.mark.parametrize("n", [99, 100])
def test_sem_cadastro_conta_investidores_com_as_fronteiras_da_populacao(
    conn: Connection, preparar_carga: Preparar, tmp_path: Path, n: int
) -> None:
    codigos = [f"sc{i}" for i in range(n)]
    preparar_carga(
        [
            # Duas compras por código: o mínimo de 100 conta investidores, não operações.
            *(operacao(c, dia) for c in codigos for dia in ("01/01/2023", "31/12/2023")),
            # Voltam a comprar no último dia do alvo: 20. Os outros só vendem ou compram depois.
            *(operacao(c, "30/06/2024") for c in codigos[:20]),
            *(operacao(c, "10/02/2024", tipo="V") for c in codigos[20:40]),
            *(operacao(c, "01/07/2024") for c in codigos[40:60]),
            # Fora do histórico do corte: compra no início exclusivo, venda e compra posterior.
            *(operacao(f"inicio{i}", "31/12/2022") for i in range(5)),
            *(operacao(f"venda{i}", "31/12/2023", tipo="V") for i in range(5)),
            *(operacao(f"depois{i}", "01/01/2024") for i in range(5)),
            operacao("pf", "31/12/2023"),
        ],
        [investidor("pf")],
    )
    construir(conn)
    linha = relatorio(conn, tmp_path / "p.csv")["2023-12-31"]
    assert linha["n_sem_cadastro"] == str(n)
    assert linha["taxa_abandono_sem_cadastro"] == ("0.8" if n == 100 else "")


def test_falha_ao_gravar_preserva_o_csv_anterior(tmp_path: Path) -> None:
    caminho = tmp_path / "p.csv"
    gravar_csv(caminho, ["a"], [{"a": 1}])

    def linhas_com_falha() -> Iterator[dict[str, object]]:
        yield {"a": 2}
        raise OSError("disco cheio")

    with pytest.raises(OSError, match="disco cheio"):
        gravar_csv(caminho, ["a"], linhas_com_falha())
    assert caminho.read_text() == "a\n1\n"
    assert list(tmp_path.iterdir()) == [caminho]
