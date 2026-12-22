"""`baixar` e `carregar` pela CLI: reconciliação, metadados, versões e erros (T12)."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from projeto_a import carga, config, download, versoes
from projeto_a.__main__ import main
from projeto_a.config import DATASET_CADASTRO, DATASET_OPERACOES
from projeto_a.versoes import versao_etapa
from tests.fixtures.portal_falso import portal_falso
from tests.fixtures.sintetico import (
    Lote,
    cadastro_padrao,
    codigos_na_amostra,
    gravar_lote,
    investidor,
    operacao,
    operacoes_padrao,
)

pytestmark = pytest.mark.integration

TABELAS = ("operacoes", "investidores_bruto", "investidores", "entidades", "metadados_pipeline")
CODIGOS = codigos_na_amostra(122)
SO_EM_A, PJ_SO_EM_A = CODIGOS[120:]  # fora dos lotes padrão


@pytest.fixture(autouse=True)
def pastas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "reports")


def esvaziar_banco(engine: Engine) -> None:
    with engine.begin() as conn:
        schema = conn.scalar(text("SELECT current_schema()"))
        conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {schema}"))


def fotografar(engine: Engine) -> dict[str, object]:
    """Conteúdo completo das tabelas finais, somas e bytes do relatório."""
    with engine.connect() as conn:
        foto: dict[str, object] = {
            tabela: sorted(repr(tuple(linha)) for linha in conn.execute(text(f"TABLE {tabela}")))
            for tabela in TABELAS
        }
        foto["somas"] = conn.execute(
            text("SELECT sum(quantidade), sum(valor_titulo), sum(valor_operacao) FROM operacoes")
        ).one()
    relatorio = config.REPORTS_DIR / "qualidade_carga.csv"
    foto["relatorio"] = relatorio.read_bytes() if relatorio.exists() else None
    return foto


def origens(engine: Engine, tabela: str) -> set[str]:
    with engine.connect() as conn:
        return set(conn.scalars(text(f"SELECT DISTINCT arquivo_origem FROM {tabela}")))


def metadados(engine: Engine) -> dict[str, dict[str, object]]:
    with engine.connect() as conn:
        return dict(conn.execute(text("SELECT etapa, conteudo FROM metadados_pipeline")).all())


def lote_a() -> tuple[Lote, Lote]:
    """O lote padrão mais linhas que o lote B não tem."""
    operacoes, cadastro = operacoes_padrao(), cadastro_padrao()
    operacoes["2024"].append(operacao(SO_EM_A, "20/03/2024", valor_operacao="777,00"))
    cadastro["de 2026"] += [
        investidor(SO_EM_A, "10/02/2026"),
        # Se esta linha sobrar, o código muda de classe em B.
        investidor(CODIGOS[0], "01/01/1900"),
        investidor(PJ_SO_EM_A, "01/01/1900"),
    ]
    return operacoes, cadastro


def gravar_a() -> None:
    gravar_lote(config.RAW_DIR, *lote_a())


def gravar_b() -> None:
    """B não tem as linhas extras de A e troca o nome de um ZIP em cada base."""
    gravar_lote(
        config.RAW_DIR,
        renomear={
            "operacoestesourodireto2024.zip": "operacoes2024-v2.zip",
            "investidorestesourodireto2026.zip": "investidores2026-v2.zip",
        },
    )


def interromper_a(engine: Engine) -> None:
    """A para no arquivo de 2025, depois do cadastro inteiro e das operações de 2023 e 2024."""
    operacoes, cadastro = lote_a()
    operacoes["2025"].append(operacao(CODIGOS[0], "15/03/2025", titulo="Tesouro Novo XYZ"))
    gravar_lote(config.RAW_DIR, operacoes, cadastro)
    assert main(["carregar"]) == 1
    assert "operacoestesourodireto2024.zip" in origens(engine, "operacoes")
    assert "investidorestesourodireto2026.zip" in origens(engine, "investidores_bruto")
    assert metadados(engine) == {}


def test_carregar_duas_vezes_da_o_mesmo_resultado(
    engine: Engine, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    gravar_lote(config.RAW_DIR)
    caplog.set_level("INFO")
    assert main(["carregar", "--pct", "10"]) == 0
    primeira = fotografar(engine)
    assert capsys.readouterr().out.strip() == str(config.REPORTS_DIR / "qualidade_carga.csv")
    assert "duração" in caplog.text
    assert "operacoestesourodireto2024.zip: 120 linhas carregadas" in caplog.text
    assert b"dura" not in primeira["relatorio"]

    assert main(["carregar", "--pct", "10"]) == 0
    assert fotografar(engine) == primeira
    assert len(primeira["operacoes"]) == 240 + 3 * 120
    assert len(primeira["entidades"]) == 120


@pytest.mark.parametrize(
    "antes_de_b", ["a_completo", "a_interrompido", "a_completo_e_interrompido"]
)
def test_b_depois_de_a_e_igual_a_b_em_banco_vazio(engine: Engine, antes_de_b: str) -> None:
    if antes_de_b != "a_interrompido":
        gravar_a()
        assert main(["carregar"]) == 0
    if antes_de_b != "a_completo":
        interromper_a(engine)
    if antes_de_b == "a_interrompido":
        assert origens(engine, "operacoes") == {
            "operacoestesourodireto2023.zip",
            "operacoestesourodireto2024.zip",
        }
    with engine.begin() as conn:
        # Sobra em `operacoes` com o nome de um ZIP que só vale para o cadastro.
        conn.execute(
            text(
                "INSERT INTO operacoes SELECT codigo_investidor, data_operacao, tipo_titulo,"
                " familia, vencimento, quantidade, valor_titulo, valor_operacao, tipo_operacao,"
                " canal, 'investidorestesourodireto2018.zip' FROM operacoes LIMIT 1"
            )
        )

    gravar_b()
    assert main(["carregar"]) == 0
    depois_de_a = fotografar(engine)
    assert main(["carregar"]) == 0
    repeticao = fotografar(engine)
    esvaziar_banco(engine)
    assert main(["carregar"]) == 0
    em_banco_vazio = fotografar(engine)

    for parte, esperado in em_banco_vazio.items():
        assert depois_de_a[parte] == esperado, parte
        assert repeticao[parte] == esperado, parte
    assert "operacoes2024-v2.zip" in origens(engine, "operacoes")
    assert not any(SO_EM_A in linha for linha in em_banco_vazio["entidades"])


def test_metadados_registram_o_lote_o_pct_e_a_cobertura(engine: Engine) -> None:
    operacoes = operacoes_padrao()
    operacoes["2024"].append(operacao("6"))  # bucket 1234: só entra com 20%
    operacoes["2026"].append(operacao(CODIGOS[0], "03/12/2026"))
    itens = gravar_lote(config.RAW_DIR, operacoes)

    assert main(["carregar", "--pct", "20"]) == 0

    conteudo = metadados(engine)["carga"]
    assert sorted(i["id"] for i in conteudo.pop("manifesto")) == sorted(i.id for i in itens)
    assert conteudo == {
        "pct": 20,
        "sal": "projeto-a",
        # A primeira operação é de 02/01: o início vem do ano completo carregado.
        "inicio_cobertura": "2023-01-01",
        "fim_cobertura": "2026-12-03",
        "versao_carga": versao_etapa("carga"),
    }
    with engine.connect() as conn:
        consulta = "SELECT count(*) FROM operacoes WHERE codigo_investidor = '6'"
        assert conn.scalar(text(consulta)) == 1


def manifest_sem_arquivo() -> None:
    (config.RAW_DIR / "manifest.json").unlink()


def manifest_corrompido() -> None:
    (config.RAW_DIR / "manifest.json").write_text("{", encoding="utf-8")


def zip_ausente() -> None:
    (config.RAW_DIR / "operacoestesourodireto2025.zip").unlink()


def editar_manifest(alterar: Callable[[list[dict[str, object]]], object]) -> Callable[[], None]:
    def editar() -> None:
        caminho = config.RAW_DIR / "manifest.json"
        itens = json.loads(caminho.read_bytes())
        alterar(itens)
        caminho.write_text(json.dumps(itens), encoding="utf-8")

    return editar


def sem(trecho: str) -> Callable[[], None]:
    def alterar(itens: list[dict[str, object]]) -> None:
        itens[:] = [i for i in itens if not str(i["nome"]).endswith(trecho)]

    return editar_manifest(alterar)


def com_mesmo_arquivo(itens: list[dict[str, object]]) -> None:
    itens[1]["url"] = str(itens[0]["url"]).upper()


@pytest.mark.parametrize(
    ("estragar", "trecho"),
    [
        (manifest_sem_arquivo, "manifest.json não existe"),
        (manifest_corrompido, "manifest.json não é um manifest válido"),
        (zip_ausente, "operacoestesourodireto2025.zip"),
        (
            lambda: gravar_lote(config.RAW_DIR, hash_invalido="operacoestesourodireto2024.zip"),
            "operacoestesourodireto2024.zip: sha256 diferente",
        ),
        (
            sem("Operações do Tesouro Direto de 2025"),
            "operações incompleto ou ambíguo no manifest (faltam: de 2025",
        ),
        (
            sem("Investidores do Tesouro Direto de 2020"),
            "cadastro incompleto ou ambíguo no manifest (faltam: de 2020",
        ),
        (sem("Investidores do Tesouro Direto de 2026"), "faltam: de 2026"),
        (sem("até 2017"), "faltam: até 2017"),
        (editar_manifest(lambda itens: itens.append(dict(itens[-1]))), "repetidos: de 2026"),
        (
            editar_manifest(lambda itens: itens.append({**itens[0], "nome": "Base completa"})),
            "inesperados: Base completa",
        ),
        (
            editar_manifest(lambda itens: itens[0].update(dataset="outro")),
            "dataset desconhecido",
        ),
        (editar_manifest(com_mesmo_arquivo), "Mais de um recurso no manifest usa o arquivo"),
    ],
    ids=[
        "manifest_ausente",
        "manifest_corrompido",
        "zip_ausente",
        "sha256_divergente",
        "ano_de_operacoes_ausente",
        "lacuna_no_cadastro",
        "ultimo_ano_do_cadastro_ausente",
        "cadastro_sem_ate_2017",
        "periodo_repetido",
        "periodo_inesperado",
        "dataset_desconhecido",
        "nome_de_arquivo_repetido",
    ],
)
def test_lote_invalido_falha_antes_de_alterar_o_banco(
    engine: Engine,
    capsys: pytest.CaptureFixture[str],
    estragar: Callable[[], object],
    trecho: str,
) -> None:
    gravar_a()
    assert main(["carregar"]) == 0
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO metadados_pipeline VALUES ('base', '{}')"))
    antes = fotografar(engine)

    gravar_b()
    estragar()
    assert main(["carregar"]) == 1

    assert trecho in capsys.readouterr().err
    assert fotografar(engine) == antes
    assert set(metadados(engine)) == {"carga", "base"}


@pytest.mark.parametrize("pct", ["0", "101"])
def test_pct_invalido_sai_com_1_sem_tocar_no_banco(
    engine: Engine, capsys: pytest.CaptureFixture[str], pct: str
) -> None:
    gravar_lote(config.RAW_DIR)
    esvaziar_banco(engine)
    assert main(["carregar", "--pct", pct]) == 1
    assert "1 a 100" in capsys.readouterr().err
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT to_regclass('operacoes')")) is None


def test_falha_no_meio_invalida_carga_e_base(engine: Engine) -> None:
    gravar_a()
    assert main(["carregar"]) == 0
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO metadados_pipeline VALUES ('base', '{}')"))
    interromper_a(engine)  # confere que os metadados ficaram vazios


def test_checagem_final_reprovada_deixa_os_dados_sem_metadados(
    engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    gravar_a()
    assert main(["carregar"]) == 0
    relatorio = (config.REPORTS_DIR / "qualidade_carga.csv").read_bytes()
    operacoes = operacoes_padrao()
    operacoes["2026"] = [operacao(CODIGOS[0], "31/10/2026")]
    gravar_lote(config.RAW_DIR, operacoes)

    assert main(["carregar"]) == 1

    assert "QUA-02: as operações vão até 2026-10-31" in capsys.readouterr().err
    assert metadados(engine) == {}
    assert len(fotografar(engine)["operacoes"]) == 240 + 2 * 120 + 1
    assert (config.REPORTS_DIR / "qualidade_carga.csv").read_bytes() == relatorio


def test_ano_sem_operacao_valida_nao_publica_cobertura(
    engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    operacoes = operacoes_padrao()
    operacoes["2024"] = [operacao(data="31/02/2024"), operacao("6")]
    gravar_lote(config.RAW_DIR, operacoes)
    assert main(["carregar"]) == 1
    assert "operacoestesourodireto2024.zip: nenhuma operação válida" in capsys.readouterr().err
    assert metadados(engine) == {}


def test_codigo_alterado_durante_a_carga_impede_publicar(
    engine: Engine,
    copia: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert versoes.RAIZ == copia
    gravar_lote(config.RAW_DIR)
    original = carga.limpar_cadastro

    def alterar_o_sql(conn: object) -> object:
        with (copia / "sql/010_tipar_operacoes.sql").open("a", encoding="utf-8") as sql:
            sql.write("-- alterado durante a carga\n")
        return original(conn)

    monkeypatch.setattr(carga, "limpar_cadastro", alterar_o_sql)
    assert main(["carregar"]) == 1
    assert "python -m projeto_a carregar" in capsys.readouterr().err
    assert metadados(engine) == {}
    assert not (config.REPORTS_DIR / "qualidade_carga.csv").exists()


def test_erro_do_banco_nao_expoe_dados_do_investidor(
    engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    # Violação de restrição: o DETAIL do PostgreSQL traz a linha inteira.
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE investidores_bruto ADD CHECK (uf <> 'XX')"))
    cadastro = cadastro_padrao()
    cadastro["de 2020"].append(investidor("987654", uf="XX"))
    gravar_lote(config.RAW_DIR, cadastro=cadastro)
    codigo = main(["carregar", "--pct", "100"])
    esvaziar_banco(engine)
    erro = capsys.readouterr().err
    assert codigo == 1
    assert "violates check constraint" in erro
    assert "987654" not in erro


def test_baixar_e_carregar_de_ponta_a_ponta(
    engine: Engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    itens = gravar_lote(tmp_path / "origem")
    with portal_falso() as portal:
        monkeypatch.setattr(download, "API_URL", portal.api)
        for item in itens:
            nome = item.url.rsplit("/", 1)[-1]
            portal.publicar(
                item.dataset, item.nome, nome, (tmp_path / "origem" / nome).read_bytes()
            )
        assert main(["baixar"]) == 0
        assert capsys.readouterr().out.strip() == str(config.RAW_DIR / "manifest.json")
        assert portal.consultas == [DATASET_CADASTRO, DATASET_OPERACOES]
        assert main(["carregar"]) == 0
        assert len(metadados(engine)["carga"]["manifesto"]) == 14

        portal.status = 503
        assert main(["baixar"]) == 1
        erro = capsys.readouterr().err
        assert f"{portal.api}?id={DATASET_CADASTRO}" in erro
        assert "503" in erro


def test_carregar_sem_database_url_sai_com_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    assert main(["carregar"]) == 1
    assert ".env.example" in capsys.readouterr().err
