import csv
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from projeto_a.carga import carregar_investidores, carregar_operacoes, limpar_cadastro
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES
from projeto_a.qualidade import (
    FIM_ALVO_TESTE,
    JANELAS_HISTORICO,
    ChecagemFalhou,
    LinhaRelatorio,
    checar_cobertura_temporal,
    checar_codigo_compra,
    cobertura_ligacao,
    conferir_carga,
    fracao_selic_preco_zero,
    gravar_relatorio,
)
from tests.fixtures.sintetico import (
    Linha,
    cadastro_padrao,
    codigos_na_amostra,
    csv_bytes,
    gravar_zip,
    investidor,
    operacao,
    operacoes_padrao,
)

pytestmark = pytest.mark.integration

Carregar = Callable[..., list[LinhaRelatorio]]


@pytest.fixture
def carregar(engine: Engine, tmp_path: Path) -> Carregar:
    def _carregar(
        operacoes: list[Linha], cadastro: list[Linha] | None = None
    ) -> list[LinhaRelatorio]:
        ops = gravar_zip(tmp_path / "o.zip", {"a.csv": csv_bytes(CABECALHO_OPERACOES, operacoes)})
        cad = gravar_zip(
            tmp_path / "c.zip", {"a.csv": csv_bytes(CABECALHO_INVESTIDORES, cadastro or [])}
        )
        linhas = carregar_operacoes(engine, ops, 10) + carregar_investidores(engine, cad, 10)
        with engine.begin() as conn:
            return linhas + limpar_cadastro(conn)

    return _carregar


def ler_csv(caminho: Path) -> dict[tuple[str, str], tuple[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return {
            (linha["checagem"], linha["chave"]): (linha["valor"], linha["detalhe"])
            for linha in csv.DictReader(arquivo)
        }


# QUA-01


def pares(total: int, compra_mais_cara: int) -> list[Linha]:
    """Um par C/V por dia; nos `compra_mais_cara` primeiros, C custa mais."""
    linhas = []
    for i in range(total):
        dia = f"{date(2023, 1, 1) + timedelta(days=i):%d/%m/%Y}"
        preco_c = "910,00" if i < compra_mais_cara else "890,00"
        linhas += [
            operacao(data=dia, valor_titulo=preco_c, tipo="C"),
            operacao(data=dia, valor_titulo="900,00", tipo="V"),
        ]
    return linhas


@pytest.mark.parametrize("mais_cara", [95, 90])
def test_codigo_de_compra_mais_caro_passa(
    engine: Engine, carregar: Carregar, mais_cara: int
) -> None:
    sem_par = [
        # Selic, retirada, só compra e vencimentos diferentes no mesmo dia não formam par.
        operacao(titulo="Tesouro Selic", valor_titulo="0,00", tipo="C"),
        operacao(titulo="Tesouro Selic", valor_titulo="1,00", tipo="V"),
        operacao(data="01/06/2026", tipo="C"),
        operacao(data="01/06/2026", valor_titulo="999,00", tipo="R"),
        operacao(data="02/06/2026", vencimento="01/01/2030", tipo="C"),
        operacao(data="02/06/2026", vencimento="01/01/2031", tipo="V"),
    ]
    carregar(pares(100, mais_cara) + sem_par)
    with engine.connect() as conn:
        linha = checar_codigo_compra(conn)
    assert linha.valor == mais_cara / 100
    assert linha.detalhe == "100 pares"


def test_preco_medio_do_par_decide_e_nao_uma_operacao_isolada(
    engine: Engine, carregar: Carregar
) -> None:
    # Em todos os pares, uma compra isolada fica abaixo da venda, mas a média fica acima.
    extras = [[*linha[:5], "899,00", *linha[6:]] for linha in pares(100, 100)[::2]]
    carregar(pares(100, 100) + extras)
    with engine.connect() as conn:
        assert checar_codigo_compra(conn).valor == 1.0


@pytest.mark.parametrize(
    ("total", "mais_cara", "trechos"),
    [
        (100, 80, ("0.8000", "100 pares")),
        (100, 89, ("0.8900", "100 pares")),
        (50, 50, ("1.0000", "50 pares")),
        (99, 99, ("1.0000", "99 pares")),
        (0, 0, ("0 pares",)),
    ],
)
def test_codigo_de_compra_falha_por_fracao_ou_poucos_pares(
    engine: Engine, carregar: Carregar, total: int, mais_cara: int, trechos: tuple[str, ...]
) -> None:
    carregar(pares(total, mais_cara))
    with engine.connect() as conn, pytest.raises(ChecagemFalhou) as erro:
        checar_codigo_compra(conn)
    for trecho in trechos:
        assert trecho in str(erro.value)


# QUA-02


MAIO, FIM_DE_JUNHO = date(2026, 5, 1), date(2026, 6, 30)


# Um mês vazio depois do alvo, como julho de 2026 na fonte, não impede a carga.
@pytest.mark.parametrize("ultima", ["30/06/2026", "05/07/2026", "05/08/2026"])
def test_cobertura_temporal_suficiente_devolve_a_data_maxima(
    engine: Engine, carregar: Carregar, ultima: str
) -> None:
    carregar([operacao(data=d) for d in ("31/05/2026", "01/06/2026", ultima)])
    with engine.connect() as conn:
        fim = checar_cobertura_temporal(conn, MAIO, FIM_DE_JUNHO)
    assert f"{fim:%d/%m/%Y}" == ultima


@pytest.mark.parametrize(
    ("datas", "citada"),
    [(["31/05/2026"], "2026-05-31"), (["29/06/2026"], "2026-06-29"), ([], "nenhuma data")],
)
def test_cobertura_temporal_curta_ou_nula_para(
    engine: Engine, carregar: Carregar, datas: list[str], citada: str
) -> None:
    carregar([operacao(data=d) for d in datas])
    with engine.connect() as conn, pytest.raises(ChecagemFalhou, match=citada) as erro:
        checar_cobertura_temporal(conn, MAIO, FIM_DE_JUNHO)
    assert "Recuar os cortes (AD-004)" in str(erro.value)


@pytest.mark.parametrize("mes", ["2023-01", "2025-03", "2026-06"])
def test_mes_sem_operacoes_dentro_das_janelas_para(
    engine: Engine, carregar: Carregar, mes: str
) -> None:
    """Do primeiro mês do histórico ao último do alvo de teste; a data máxima não acusa a falta."""
    ano, numero = mes.split("-")
    operacoes = sum(operacoes_padrao().values(), [])
    carregar([op for op in operacoes if op[1][3:] != f"{numero}/{ano}"], [])
    with engine.connect() as conn, pytest.raises(ChecagemFalhou) as erro:
        conferir_carga(conn, 10)
    assert f"nenhuma operação em {mes}, dentro" in str(erro.value)


# QUA-03 e AD-008


def test_janelas_e_fim_do_alvo_seguem_ad_004() -> None:
    assert [(str(i), str(f)) for i, f in JANELAS_HISTORICO] == [
        ("2022-12-31", "2023-12-31"),
        ("2023-06-30", "2024-06-30"),
        ("2023-12-31", "2024-12-31"),
        ("2024-06-30", "2025-06-30"),
        ("2024-12-31", "2025-12-31"),
    ]
    assert str(FIM_ALVO_TESTE) == "2026-06-30"


def test_cobertura_da_ligacao_no_total_e_entre_compradores_da_janela(
    engine: Engine, carregar: Carregar
) -> None:
    codigos = codigos_na_amostra(10)
    operacoes = [operacao(c, "15/08/2023") for c in codigos]
    operacoes += [operacao(codigos[0], "16/08/2023")]  # o mesmo código conta uma vez
    # Na segunda janela, (2023-12-31, 2024-12-31], compram só o primeiro e o último código.
    operacoes += [
        operacao(codigos[0], "01/01/2024"),
        operacao(codigos[9], "31/12/2024"),
        operacao(codigos[1], "31/12/2023"),  # limite inicial: fora
        operacao(codigos[2], "01/01/2025"),  # depois do fim: fora
        operacao(codigos[3], "01/08/2024", tipo="V"),  # venda não é compra
    ]
    # Oito dos dez códigos têm cadastro; o primeiro, em duas instituições.
    cadastro = [investidor(c) for c in codigos[:8]] + [investidor(codigos[0], "11/02/2020")]
    carregar(operacoes, cadastro)
    with engine.connect() as conn:
        total, janela = cobertura_ligacao(conn, [(date(2023, 12, 31), date(2024, 12, 31))])
    assert (total.valor, total.n_investidores) == (80.0, 10)
    assert (janela.valor, janela.n_investidores) == (50.0, 2)


@pytest.mark.parametrize("codigos_com_operacao", [99, 100])
def test_cobertura_so_e_publicada_a_partir_de_100_investidores(
    engine: Engine, carregar: Carregar, tmp_path: Path, codigos_com_operacao: int
) -> None:
    """99 fica suprimido e 100 é publicado, no total e na janela."""
    codigos = codigos_na_amostra(codigos_com_operacao)
    ligados = 80
    # Duas operações por código: o limite conta investidores, não operações.
    operacoes = [operacao(c, dia) for c in codigos for dia in ("15/08/2023", "16/08/2023")]
    carregar(operacoes, [investidor(c) for c in codigos[:ligados]])
    with engine.connect() as conn:
        linhas = cobertura_ligacao(conn, [JANELAS_HISTORICO[0]])
    assert [linha.n_investidores for linha in linhas] == [codigos_com_operacao] * 2

    caminho = tmp_path / "saida" / "qualidade_carga.csv"
    gravar_relatorio(linhas, caminho)

    if codigos_com_operacao == 100:
        esperado = ("80.0", "80 de 100 códigos")
    else:
        esperado = ("suprimido", "menos de 100 investidores")
    assert ler_csv(caminho) == {
        ("cobertura_ligacao_pct", "total"): esperado,
        ("cobertura_ligacao_pct", "compradores (2022-12-31, 2023-12-31]"): esperado,
    }


def test_supressao_e_por_grupo_quando_so_a_janela_e_pequena(
    engine: Engine, carregar: Carregar, tmp_path: Path
) -> None:
    codigos = codigos_na_amostra(100)
    # Todos operam, mas só 99 compram na janela.
    operacoes = [operacao(c, "15/08/2023") for c in codigos[:99]]
    operacoes.append(operacao(codigos[99], "15/01/2024"))
    carregar(operacoes, [investidor(c) for c in codigos[:80]])
    caminho = tmp_path / "qualidade_carga.csv"
    with engine.connect() as conn:
        gravar_relatorio(cobertura_ligacao(conn, [JANELAS_HISTORICO[0]]), caminho)
    assert [valor for valor, _ in ler_csv(caminho).values()] == ["80.0", "suprimido"]
    assert "80.8" not in caminho.read_text(encoding="utf-8")  # 80 de 99


# QUA-04 (o caso na staging está em test_tipar_operacoes.py)


def test_titulo_desconhecido_para_a_carga_antes_de_inserir(
    engine: Engine, carregar: Carregar
) -> None:
    with pytest.raises(ChecagemFalhou, match=r"o\.zip.*Tesouro Novo XYZ"):
        carregar([operacao(), operacao(titulo="Tesouro Novo XYZ")])
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM operacoes")) == 0


# QUA-05 e AMO-04


def test_fracao_do_selic_com_preco_zero(engine: Engine, carregar: Carregar) -> None:
    selic = [
        operacao(titulo="Tesouro Selic", valor_titulo=v) for v in ("0,00", "0,00", "0,00", "9,00")
    ]
    carregar([*selic, operacao(valor_titulo="0,00")])
    with engine.connect() as conn:
        assert fracao_selic_preco_zero(conn).valor == 0.75
    carregar([operacao()])
    with engine.connect() as conn:
        assert fracao_selic_preco_zero(conn).valor == "sem operações"


def test_relatorio_traz_codigos_amostrados_em_cada_base_na_ordem_recebida(
    carregar: Carregar, tmp_path: Path
) -> None:
    a, b, c = codigos_na_amostra(3)
    linhas = carregar([operacao(a), operacao(a), operacao("6")], [investidor(x) for x in (a, b, c)])
    caminho = tmp_path / "qualidade_carga.csv"
    gravar_relatorio([LinhaRelatorio("fracao", "x", 1 / 3), *linhas], caminho)

    conteudo = caminho.read_bytes()
    assert conteudo.startswith(b"checagem,chave,valor,detalhe\nfracao,x,0.3333,\n")
    relatorio = ler_csv(caminho)
    assert list(relatorio)[1:] == [(linha.checagem, linha.chave) for linha in linhas]
    assert relatorio["codigos_amostrados", "operacoes"][0] == "1"
    assert relatorio["codigos_amostrados", "cadastro"][0] == "3"


def test_conferir_carga_aceita_mes_vazio_logo_depois_do_alvo_do_teste(
    engine: Engine, carregar: Carregar
) -> None:
    """É o caso real: julho de 2026 falta na fonte, e o alvo do teste termina em junho."""
    mes = FIM_ALVO_TESTE + timedelta(days=1)
    operacoes = sum(operacoes_padrao().values(), [])
    sem_o_mes = [op for op in operacoes if not op[1].endswith(f"{mes:/%m/%Y}")]
    assert len(sem_o_mes) < len(operacoes)
    carregar(sem_o_mes, sum(cadastro_padrao().values(), []))
    with engine.connect() as conn:
        assert conferir_carga(conn, 10)[1] == date(2026, 11, 30)


def test_conferir_carga_reune_as_checagens_no_relatorio(
    engine: Engine, carregar: Carregar, tmp_path: Path
) -> None:
    carregar(sum(operacoes_padrao().values(), []), sum(cadastro_padrao().values(), []))
    with engine.connect() as conn:
        linhas, fim_cobertura = conferir_carga(conn, 10)
    assert fim_cobertura == date(2026, 11, 30)

    caminho = tmp_path / "qualidade_carga.csv"
    gravar_relatorio(linhas, caminho)
    relatorio = ler_csv(caminho)
    assert relatorio["amostra", "pct"][0] == "10"
    assert relatorio["amostra", "sal"][0] == "projeto-a"
    assert relatorio["codigo_compra_mais_caro", "C"] == ("1.0", "120 pares")
    assert relatorio["fim_cobertura", "operacoes"][0] == "2026-11-30"
    assert relatorio["cobertura_ligacao_pct", "total"] == ("100.0", "120 de 120 códigos")
    assert sum(checagem == "cobertura_ligacao_pct" for checagem, _ in relatorio) == 6
    assert relatorio["selic_preco_zero", "selic"][0] == "1.0"


def test_falha_ao_gravar_preserva_o_relatorio_anterior(tmp_path: Path) -> None:
    caminho = tmp_path / "qualidade_carga.csv"
    gravar_relatorio([LinhaRelatorio("a", "b", 1)], caminho)
    antes = caminho.read_bytes()

    def linhas_com_falha() -> Iterator[LinhaRelatorio]:
        yield LinhaRelatorio("c", "d", 2)
        raise OSError("disco cheio")

    with pytest.raises(OSError, match="disco cheio"):
        gravar_relatorio(linhas_com_falha(), caminho)
    assert caminho.read_bytes() == antes
    assert list(tmp_path.iterdir()) == [caminho]
