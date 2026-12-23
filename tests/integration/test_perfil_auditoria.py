"""Relacionamento, perfil e auditoria no corte 2024-05-31 (VAR-04 e VAR-05)."""

from collections.abc import Callable

import pytest
from sqlalchemy import Connection

from projeto_a.cortes import gravar_cortes
from projeto_a.variaveis import criar_tabelas
from tests.fixtures.sintetico import Linha, investidor, operacao
from tests.integration.conftest import Preparar, linhas_do_corte

pytestmark = pytest.mark.integration

Tabela = dict[str, dict[str, object]]
Construir = Callable[[list[Linha]], tuple[Tabela, Tabela]]


@pytest.fixture
def construir(conn: Connection, preparar_carga: Preparar) -> Construir:
    """Constrói a base com uma compra por código e devolve o perfil e a auditoria do corte."""

    def _construir(cadastro: list[Linha]) -> tuple[Tabela, Tabela]:
        codigos = sorted({linha[0] for linha in cadastro} - {"extracao"})
        preparar_carga([operacao(c, "31/05/2024") for c in codigos], cadastro)
        gravar_cortes(conn)
        criar_tabelas(conn)
        perfil = linhas_do_corte(conn, "relacionamento_perfil")
        auditoria = linhas_do_corte(conn, "auditoria_cortes")
        assert set(perfil) == set(auditoria) == set(codigos)
        return perfil, auditoria

    return _construir


def test_so_contam_as_instituicoes_abertas_ate_o_corte(construir: Construir) -> None:
    perfil, _ = construir(
        [
            investidor("tres", "31/05/2024", uf="AC", profissao="A"),
            investidor("tres", "31/05/2023", uf="SP", profissao="Z"),
            investidor("tres", "01/06/2024", uf="AC", profissao="A"),
            # Data não informada (1900) vira NULL e não conta.
            investidor("tres", "01/01/1900", uf="AC", profissao="A"),
            investidor("no_corte", "31/05/2024", uf="RJ", profissao="B"),
        ]
    )
    assert perfil == {
        "tres": {"dias_desde_adesao": 366, "n_instituicoes": 2, "uf": "SP", "profissao": "Z"},
        "no_corte": {"dias_desde_adesao": 0, "n_instituicoes": 1, "uf": "RJ", "profissao": "B"},
    }


def test_sem_adesao_ate_o_corte_o_perfil_e_nulo(construir: Construir) -> None:
    perfil, auditoria = construir(
        [investidor("depois", "01/06/2024"), investidor("nao_informada", "01/01/1900")]
    )
    vazio = {"dias_desde_adesao": None, "n_instituicoes": 0, "uf": None, "profissao": None}
    assert perfil == {"depois": vazio, "nao_informada": vazio}
    sem_dados = {"genero": None, "faixa_etaria": "ignorada", "regiao": "Ignorada"}
    assert auditoria == {"depois": sem_dados, "nao_informada": sem_dados}


def test_empate_na_adesao_usa_menor_uf_e_depois_menor_profissao(construir: Construir) -> None:
    perfil, _ = construir(
        [
            investidor("uf", uf="SP", profissao="A"),
            investidor("uf", uf="BA", profissao="Z"),
            investidor("profissao", uf="SP", profissao="MÉDICO"),
            investidor("profissao", uf="SP", profissao="ATOR"),
            # Ordem por byte: maiúscula antes de minúscula em qualquer localidade.
            investidor("caixa", uf="SP", profissao="a"),
            investidor("caixa", uf="SP", profissao="B"),
            # Vazio fica por último.
            investidor("vazia", uf="", profissao="A"),
            investidor("vazia", uf="SP", profissao="Z"),
        ]
    )
    casos = ("uf", "profissao", "caixa", "vazia")
    assert [(perfil[c]["uf"], perfil[c]["profissao"]) for c in casos] == [
        ("BA", "Z"),
        ("SP", "ATOR"),
        ("SP", "B"),
        ("SP", "Z"),
    ]


def test_estrangeiro_uf_vazia_e_genero(construir: Construir) -> None:
    perfil, auditoria = construir(
        [
            investidor("fora", uf="SP", pais="CHILE", genero="M"),
            investidor("vazia", uf="", genero="N"),
            # Vazio entre aspas chega ao banco como texto vazio, não NULL.
            investidor("aspas", uf='""', profissao='""', pais='""', genero="N"),
            investidor("dentro", uf="SP", genero="F"),
        ]
    )
    assert {c: linha["uf"] for c, linha in perfil.items()} == {
        "fora": "EX",
        "vazia": None,
        "aspas": None,
        "dentro": "SP",
    }
    assert perfil["aspas"]["profissao"] is None
    assert {c: (linha["genero"], linha["regiao"]) for c, linha in auditoria.items()} == {
        "fora": ("M", "Exterior"),
        "vazia": (None, "Ignorada"),
        "aspas": (None, "Ignorada"),
        "dentro": ("F", "Sudeste"),
    }


def test_genero_e_idade_vem_da_menor_adesao(construir: Construir) -> None:
    _, auditoria = construir(
        [
            investidor("a", "10/02/2019", genero="M", idade="050"),
            investidor("a", "10/02/2020", genero="F", idade="030"),
            investidor("extracao", "31/05/2024"),
        ]
    )
    assert (auditoria["a"]["genero"], auditoria["a"]["faixa_etaria"]) == ("M", "45–59")


def test_no_empate_de_adesao_o_campo_informado_vem_primeiro(construir: Construir) -> None:
    # A ordem física das linhas muda com o código: 12 códigos por caso cobrem as duas ordens.
    # Um campo por vez: o desempate de um não pode esconder a falta do outro.
    numeros = range(12)
    perfil, auditoria = construir(
        [
            *(investidor(f"genero{i}", genero=g) for i in numeros for g in ("F", "N")),
            *(investidor(f"idade{i}", idade=v) for i in numeros for v in ("050", "00*")),
            *(investidor(f"profissao{i}", profissao=v) for i in numeros for v in ("Z", "")),
            investidor("extracao", "31/05/2024"),
        ]
    )
    assert [auditoria[f"genero{i}"]["genero"] for i in numeros] == ["F"] * 12
    assert [auditoria[f"idade{i}"]["faixa_etaria"] for i in numeros] == ["45–59"] * 12
    assert [perfil[f"profissao{i}"]["profissao"] for i in numeros] == ["Z"] * 12


def test_faixa_etaria_e_a_idade_no_corte(construir: Construir) -> None:
    # Extração em 2027-05-31: 3 anos completos depois do corte.
    idades = {
        "id27": "030", "id24": "027", "id25": "028", "id34": "037", "id35": "038", "id44": "047",
        "id45": "048", "id59": "062", "id60": "063", "sem_idade": "00*",
    }  # fmt: skip
    cadastro = [investidor(codigo, idade=idade) for codigo, idade in idades.items()]
    _, auditoria = construir([*cadastro, investidor("extracao", "31/05/2027")])
    assert {codigo: linha["faixa_etaria"] for codigo, linha in auditoria.items()} == {
        "id27": "25–34",
        "id24": "<25",
        "id25": "25–34",
        "id34": "25–34",
        "id35": "35–44",
        "id44": "35–44",
        "id45": "45–59",
        "id59": "45–59",
        "id60": "≥60",
        "sem_idade": "ignorada",
    }


def test_so_anos_completos_descontam_da_idade(construir: Construir) -> None:
    # Um dia antes de completar o terceiro ano: 27 − 2 = 25.
    _, auditoria = construir([investidor("a", idade="027"), investidor("extracao", "30/05/2027")])
    assert auditoria["a"]["faixa_etaria"] == "25–34"


def test_regiao_de_cada_uf(construir: Construir) -> None:
    ufs = {
        "Norte": "AC AM AP PA RO RR TO",
        "Nordeste": "AL BA CE MA PB PE PI RN SE",
        "Centro-Oeste": "DF GO MS MT",
        "Sudeste": "ES MG RJ SP",
        "Sul": "PR RS SC",
    }
    regiao_da_uf = {uf: regiao for regiao, lista in ufs.items() for uf in lista.split()}
    assert len(regiao_da_uf) == 27
    _, auditoria = construir([investidor(uf, uf=uf) for uf in regiao_da_uf])
    assert {uf: linha["regiao"] for uf, linha in auditoria.items()} == regiao_da_uf
