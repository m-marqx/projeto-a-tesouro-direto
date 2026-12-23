"""`base_modelo`, proveniência e comando `variaveis` (VAR-05, AD-010)."""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Connection, Engine, text

from projeto_a import config, cortes, db
from projeto_a.__main__ import main
from projeto_a.cortes import CORTES, CoberturaInsuficiente, montar_cortes
from projeto_a.variaveis import CATEGORICAS, FEATURES, construir, exigir_base_atual, ler_base
from projeto_a.versoes import VersaoError, versao_etapa
from tests.fixtures.sintetico import Linha, investidor, operacao
from tests.integration.conftest import Preparar, linhas_do_corte

pytestmark = pytest.mark.integration

DERIVADAS = (
    "cortes",
    "populacao",
    "rfv",
    "diversidade_saidas_canal",
    "vencimentos",
    "relacionamento_perfil",
    "base_modelo",
    "auditoria_cortes",
)


@pytest.fixture(autouse=True)
def reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "reports")
    return tmp_path / "reports"


def cenario() -> tuple[list[Linha], list[Linha]]:
    """Dois investidores com compras em todos os cortes e um só no primeiro, sem perfil."""
    dias = [f"{c.data:%d/%m/%Y}" for c in CORTES]
    operacoes = [operacao(codigo, dia) for codigo in ("a", "b") for dia in dias]
    operacoes += [
        operacao("sem_perfil", "15/11/2023", "Tesouro Selic", valor_operacao="10,50"),
        operacao("a", dias[0], "Tesouro IPCA+", "15/08/2024", valor_operacao="50,25", canal="H"),
        operacao("a", dias[0], tipo="V", valor_operacao="5,00"),
        # Uma só na janela de 6 meses e outra só na de 12: cada janela tem o seu valor.
        operacao("a", "10/01/2024", "Tesouro Selic", valor_operacao="200,00"),
        operacao("a", "10/08/2023", "Tesouro Selic", valor_operacao="300,00"),
    ]
    cadastro = [
        investidor("b"),
        investidor("a", "10/02/2020", uf="RJ", profissao="ATOR"),
        investidor("sem_perfil", "10/02/2025"),
    ]
    return operacoes, cadastro


CHAVES = [
    (corte.data, codigo)
    for corte in CORTES
    for codigo in ("a", "b", "sem_perfil")
    if codigo != "sem_perfil" or corte is CORTES[0]
]


def foto(engine: Engine) -> dict[str, list[str]]:
    with engine.connect() as conn:
        return {
            tabela: sorted(repr(tuple(linha)) for linha in conn.execute(text(f"TABLE {tabela}")))
            for tabela in DERIVADAS
        }


def metadados(engine: Engine) -> dict[str, dict[str, object]]:
    with engine.connect() as conn:
        return dict(conn.execute(text("SELECT etapa, conteudo FROM metadados_pipeline")).all())


def test_base_tem_uma_linha_por_corte_e_codigo_com_as_colunas_da_spec(
    conn: Connection, preparar_carga: Preparar
) -> None:
    preparar_carga(*cenario())
    construir(conn)
    tipos = dict(
        conn.execute(
            text(
                "SELECT column_name, data_type FROM information_schema.columns"
                " WHERE table_schema = current_schema() AND table_name = 'base_modelo'"
                " ORDER BY ordinal_position"
            )
        ).all()
    )
    assert tuple(tipos) == ("corte", "papel", "codigo_investidor", "alvo", *FEATURES)
    assert tipos["alvo"] == "smallint"
    tipo = {"valor": "numeric", "part": "double precision", "prop": "double precision"}
    assert {c: tipos[c] for c in FEATURES} == {
        c: "text" if c in CATEGORICAS else tipo.get(c.split("_")[0], "integer") for c in FEATURES
    }
    linhas = conn.execute(
        text("SELECT corte, codigo_investidor, papel FROM base_modelo ORDER BY 1, 2")
    ).all()
    papeis = {c.data: c.papel for c in CORTES}
    assert linhas == [(corte, codigo, papeis[corte]) for corte, codigo in CHAVES]


def test_ler_base_filtra_papeis_e_converte_os_tipos(
    conn: Connection, preparar_carga: Preparar
) -> None:
    preparar_carga(*cenario())
    construir(conn)
    base = ler_base(conn, ["treino", "validacao"])
    assert list(base.columns) == ["corte", "papel", "codigo_investidor", "alvo", *FEATURES]
    assert list(zip(base["corte"], base["codigo_investidor"], strict=True)) == [
        chave for chave in CHAVES if chave[0] != date(2026, 5, 31)
    ]
    assert set(ler_base(conn, ["teste"])["papel"]) == {"teste"}
    numericas = [c for c in FEATURES if c not in CATEGORICAS]
    assert (base[numericas].dtypes == "float64").all()
    # 900 (prefixado) + 50,25 (IPCA+, vence na janela do alvo) no dia do corte, e uma venda.
    assert base.iloc[0][list(FEATURES)].to_dict() == {
        "dias_desde_ultima_compra": 0,
        "n_dias_compra_3m": 1,
        "n_dias_compra_6m": 2,
        "n_dias_compra_12m": 3,
        "valor_compras_3m": 950.25,
        "valor_compras_6m": 1150.25,
        "valor_compras_12m": 1450.25,
        "n_tipos_titulo_12m": 3,
        "part_selic_12m": pytest.approx(500 / 1450.25),
        "part_prefixado_12m": pytest.approx(900 / 1450.25),
        "part_ipca_12m": pytest.approx(50.25 / 1450.25),
        "part_ntnb1_12m": 0,
        "part_outros_12m": 0,
        "n_dias_saida_12m": 1,
        "valor_saidas_12m": 5,
        "prop_homebroker_12m": pytest.approx(1 / 5),
        "valor_a_vencer_6m": 50.25,
        "dias_desde_adesao": 1572,
        "n_instituicoes": 1,
        "uf": "RJ",
        "profissao": "ATOR",
    }
    sem_perfil = base.iloc[2]
    assert sem_perfil[["dias_desde_adesao", "uf", "profissao"]].isna().all()
    assert sem_perfil["n_instituicoes"] == 0


def test_ler_base_ordena_os_codigos_por_byte(conn: Connection, preparar_carga: Preparar) -> None:
    codigos = ["b", "10", "a", "B", "9", "1", "c", "A"]
    preparar_carga([operacao(c, "31/05/2024") for c in codigos], [investidor(c) for c in codigos])
    construir(conn)
    # Ordem física contrária à esperada: sem ORDER BY a leitura sairia assim.
    conn.execute(text("CREATE TEMP TABLE copia AS TABLE base_modelo"))
    conn.execute(text("TRUNCATE base_modelo"))
    conn.execute(
        text(
            "INSERT INTO base_modelo SELECT * FROM copia"
            ' ORDER BY corte DESC, codigo_investidor COLLATE "C" DESC'
        )
    )
    base = ler_base(conn, ["treino"])
    primeiro = base[base["corte"] == CORTES[0].data]
    assert primeiro["codigo_investidor"].tolist() == ["1", "10", "9", "A", "B", "a", "b", "c"]
    assert base["corte"].is_monotonic_increasing


def test_toda_tabela_derivada_tem_chave_primaria(
    conn: Connection, preparar_carga: Preparar
) -> None:
    preparar_carga(*cenario())
    construir(conn)
    chaves = conn.execute(
        text(
            "SELECT conrelid::regclass::text, pg_get_constraintdef(oid) FROM pg_constraint"
            " WHERE contype = 'p' AND connamespace = current_schema()::regnamespace"
        )
    ).all()
    esperada = "PRIMARY KEY (corte, codigo_investidor)"
    assert {t: d for t, d in chaves if t in DERIVADAS} == {
        **dict.fromkeys(DERIVADAS, esperada),
        "cortes": "PRIMARY KEY (corte)",
    }


def test_comando_variaveis_duas_vezes_da_tabelas_e_csv_identicos(
    engine: Engine,
    preparar_carga: Preparar,
    reports: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    preparar_carga(*cenario())
    caminho = reports / "populacao_cortes.csv"
    resultados = []
    for _ in range(2):
        assert main(["variaveis"]) == 0
        assert capsys.readouterr().out.strip() == str(caminho)
        resultados.append((foto(engine), metadados(engine), caminho.read_bytes()))
    assert resultados[0] == resultados[1]
    assert all(resultados[0][0].values())


def test_sem_carga_sai_com_1_e_a_instrucao(
    engine: Engine, preparar_carga: Preparar, reports: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def falha() -> None:
        assert main(["variaveis"]) == 1
        assert "python -m projeto_a carregar" in capsys.readouterr().err
        assert not reports.exists()

    falha()  # tabelas da carga vazias, sem metadados
    preparar_carga()
    falha()  # metadados sem nenhuma operação
    preparar_carga([operacao("a", "31/05/2024")])
    falha()  # operações sem nenhuma entidade
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE metadados_pipeline"))
    falha()  # banco em que `carregar` nunca rodou


def test_metadados_da_base_registram_a_proveniencia(
    engine: Engine, preparar_carga: Preparar
) -> None:
    preparar_carga(*cenario())
    assert main(["variaveis"]) == 0
    registrados = metadados(engine)
    base = registrados["base"]
    assert base.pop("carga") == registrados["carga"]
    cortes_gravados = base.pop("cortes")
    assert base == {
        "meses_historico_vencimentos": 17,
        "codigo_compra": "C",
        "features": list(FEATURES),
        "versao_base": versao_etapa("base"),
    }
    assert [c["data"] for c in cortes_gravados] == [str(c.data) for c in CORTES]
    assert cortes_gravados[4] == {
        "data": "2026-05-31",
        "papel": "teste",
        "inicio_3m": "2026-02-28",
        "inicio_6m": "2025-11-30",
        "inicio_12m": "2025-05-31",
        "inicio_vencimentos": "2024-12-31",
        "meses_historico_vencimentos": 17,
        "fim_alvo": "2026-11-30",
    }


def acrescentar(arquivo: Path) -> None:
    with arquivo.open("a", encoding="utf-8") as saida:
        saida.write("\n-- alterado\n")


def test_carga_de_outro_codigo_exige_carregar_antes_de_escrever(
    engine: Engine, preparar_carga: Preparar, copia: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    preparar_carga(*cenario())
    assert main(["variaveis"]) == 0
    antes = foto(engine), metadados(engine)
    acrescentar(copia / "sql/010_tipar_operacoes.sql")
    assert main(["variaveis"]) == 1
    assert "python -m projeto_a carregar" in capsys.readouterr().err
    assert (foto(engine), metadados(engine)) == antes
    with engine.connect() as conn, pytest.raises(VersaoError, match="projeto_a carregar"):
        exigir_base_atual(conn)


def test_carga_sem_versao_exige_carregar_antes_de_escrever(
    engine: Engine, preparar_carga: Preparar, capsys: pytest.CaptureFixture[str]
) -> None:
    preparar_carga(*cenario())
    assert main(["variaveis"]) == 0
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE metadados_pipeline SET conteudo = conteudo - 'versao_carga'"
                " WHERE etapa = 'carga'"
            )
        )
    antes = foto(engine), metadados(engine)
    assert main(["variaveis"]) == 1
    assert "python -m projeto_a carregar" in capsys.readouterr().err
    assert (foto(engine), metadados(engine)) == antes


def test_falha_no_meio_deixa_a_base_sem_metadados_e_preserva_as_tabelas(
    engine: Engine,
    preparar_carga: Preparar,
    copia: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO")
    preparar_carga(*cenario())
    assert main(["variaveis"]) == 0
    antes = foto(engine)
    monkeypatch.setattr(db, "SQL_DIR", copia / "sql")
    (copia / "sql/121_diversidade_saidas_canal.sql").write_text("SELECT 1/0", encoding="utf-8")
    assert main(["variaveis"]) == 1
    assert "division by zero" in capsys.readouterr().err
    assert "121_diversidade_saidas_canal.sql" in caplog.messages[-1]
    assert set(metadados(engine)) == {"carga"}
    assert foto(engine) == antes
    with engine.connect() as conn, pytest.raises(VersaoError, match="projeto_a variaveis"):
        exigir_base_atual(conn)


def test_carga_trocada_durante_a_construcao_impede_publicar(
    engine: Engine,
    preparar_carga: Preparar,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    preparar_carga(*cenario())

    def trocar(conn: Connection) -> None:
        conn.execute(text("UPDATE metadados_pipeline SET conteudo = conteudo || '{\"pct\": 20}'"))
        conn.commit()

    monkeypatch.setattr("projeto_a.variaveis.criar_tabelas", trocar)
    assert main(["variaveis"]) == 1
    assert "A carga mudou durante a construção" in capsys.readouterr().err
    assert set(metadados(engine)) == {"carga"}


def test_codigo_alterado_durante_a_construcao_impede_publicar(
    engine: Engine,
    preparar_carga: Preparar,
    copia: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    preparar_carga(*cenario())

    def alterar(conn: Connection) -> None:
        acrescentar(copia / "sql/120_rfv.sql")

    monkeypatch.setattr("projeto_a.variaveis.criar_tabelas", alterar)
    assert main(["variaveis"]) == 1
    assert "python -m projeto_a variaveis" in capsys.readouterr().err
    assert set(metadados(engine)) == {"carga"}


def test_exigir_base_atual_recusa_sql_alterado_e_aceita_documentacao(
    conn: Connection, preparar_carga: Preparar, copia: Path
) -> None:
    preparar_carga(*cenario())
    construir(conn)
    assert exigir_base_atual(conn)["versao_base"] == versao_etapa("base")
    acrescentar(copia / "README.md")
    exigir_base_atual(conn)
    acrescentar(copia / "sql/120_rfv.sql")  # mesmos nomes de colunas
    with pytest.raises(VersaoError, match="python -m projeto_a variaveis"):
        exigir_base_atual(conn)


@pytest.mark.parametrize(
    ("chave", "valor"),
    [("carga", '{"pct": 20}'), ("codigo_compra", '"V"'), ("features", '["uf"]')],
)
def test_exigir_base_atual_recusa_base_de_outro_contexto(
    conn: Connection, preparar_carga: Preparar, chave: str, valor: str
) -> None:
    preparar_carga(*cenario())
    construir(conn)
    conn.execute(
        text(
            "UPDATE metadados_pipeline SET conteudo = conteudo ||"
            " jsonb_build_object(CAST(:chave AS text), CAST(:valor AS jsonb))"
            " WHERE etapa = 'base'"
        ),
        {"chave": chave, "valor": valor},
    )
    with pytest.raises(VersaoError, match=f"{chave}.*projeto_a variaveis"):
        exigir_base_atual(conn)


def test_calendario_trocado_sem_cobertura_nao_escreve_e_recusa_a_base_antiga(
    engine: Engine,
    preparar_carga: Preparar,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cortes, "CORTES", montar_cortes(date(2026, 4, 30)))
    preparar_carga([operacao("a", "30/04/2024")], [investidor("a")], fim_cobertura="2026-10-31")
    assert main(["variaveis"]) == 0
    with engine.connect() as conn:
        assert exigir_base_atual(conn)["meses_historico_vencimentos"] == 16
        assert set(linhas_do_corte(conn, "base_modelo", date(2024, 4, 30))) == {"a"}
    antes = foto(engine), metadados(engine)

    # De volta a maio, a carga não cobre o alvo de teste.
    monkeypatch.setattr(cortes, "CORTES", CORTES)
    assert main(["variaveis"]) == 1
    erro = capsys.readouterr().err
    assert "2026-10-31" in erro
    assert "2026-11-30" in erro
    assert (foto(engine), metadados(engine)) == antes
    with engine.connect() as conn, pytest.raises(CoberturaInsuficiente):
        exigir_base_atual(conn)


def test_calendario_trocado_com_cobertura_pede_variaveis(
    conn: Connection, preparar_carga: Preparar, monkeypatch: pytest.MonkeyPatch
) -> None:
    preparar_carga(*cenario())
    construir(conn)
    monkeypatch.setattr(cortes, "CORTES", montar_cortes(date(2026, 4, 30)))
    with pytest.raises(VersaoError, match="cortes.*projeto_a variaveis"):
        exigir_base_atual(conn)
