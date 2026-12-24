"""FIG-01 a FIG-03: figuras do README a partir dos CSVs."""

from pathlib import Path

import pytest
from matplotlib.collections import LineCollection
from matplotlib.dates import date2num
from matplotlib.figure import Figure
from matplotlib.image import imread

from projeto_a import config
from projeto_a.__main__ import main
from projeto_a.cortes import CORTES
from projeto_a.figuras import (
    figura_calibracao,
    figura_captura,
    figura_cortes,
    figura_estabilidade,
    figura_km,
    gerar_todas,
)

NOMES = ["calibracao.png", "captura.png", "cortes.png", "estabilidade.png", "km.png"]
CSVS = {
    "captura.csv": """modelo,k,captura
recencia,0.05,0.07
recencia,0.1,0.13
logistica,0.05,0.08
logistica,0.1,0.15
hgb_31_0.1,0.05,0.09
hgb_31_0.1,0.1,0.16
""",
    # O bin suprimido traz valores para provar que a marca basta para omiti-lo.
    "calibracao.csv": """modelo,bin,suprimido,n,prob_media,taxa_observada
recencia,1,False,100,0.2,0.3
recencia,2,False,100,0.6,0.7
recencia,todos,False,200,0.4,0.5
logistica,1,False,100,0.1,0.15
logistica,2,True,99,0.8,0.9
logistica,todos,False,199,0.45,0.55
hgb_31_0.1,1,False,100,0.25,0.35
hgb_31_0.1,2,True,99,,
hgb_31_0.1,todos,False,199,0.5,0.6
""",
    "estabilidade.csv": """corte,papel,modelo,taxa_base,pr_auc
2025-05-31,treino,recencia,0.62,0.71
2025-11-30,validacao,recencia,0.61,0.72
2025-11-30,validacao,logistica,0.61,0.82
2026-05-31,teste,recencia,,
2026-05-31,teste,logistica,,
""",
    "km_sobrevivencia.csv": """grupo,suprimido,tempo_dias,sobrevivencia,ic_inferior,ic_superior
selic,False,30,0.7,0.68,0.72
selic,False,90,0.6,0.57,0.63
selic,False,180,0.5,0.46,0.54
selic,False,365,0.4,0.35,0.45
ntnb1,False,30,0.9,0.88,0.92
ntnb1,False,90,0.8,0.77,0.83
ntnb1,False,180,0.75,0.71,0.79
ntnb1,False,365,0.65,0.6,0.7
ipca,True,30,0.33,0.32,0.34
outros,True,,,,
""",
}
COMANDO = {
    "captura.csv": "avaliar-teste",
    "calibracao.csv": "avaliar-teste",
    "estabilidade.csv": "treinar",
    "km_sobrevivencia.csv": "hipoteses",
}


@pytest.fixture
def reports(tmp_path: Path) -> Path:
    for nome, conteudo in CSVS.items():
        (tmp_path / nome).write_text(conteudo, encoding="utf-8")
    return tmp_path


@pytest.fixture
def desenhadas(monkeypatch: pytest.MonkeyPatch) -> list[Figure]:
    """As figuras gravadas, para conferir o que foi desenhado."""
    figuras: list[Figure] = []
    original = Figure.savefig

    def gravar(fig: Figure, *args: object, **kwargs: object) -> None:
        figuras.append(fig)
        original(fig, *args, **kwargs)

    monkeypatch.setattr(Figure, "savefig", gravar)
    return figuras


def pontos(linha: object) -> list[tuple[float, float]]:
    return [(round(float(x), 6), round(float(y), 6)) for x, y in linha.get_xydata()]


def test_comando_grava_os_cinco_png_sem_abrir_o_banco(
    reports: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def proibido(*args: object, **kwargs: object) -> None:
        raise AssertionError("figuras abriu o banco")

    monkeypatch.setattr("projeto_a.db.criar_engine", proibido)
    monkeypatch.setattr("projeto_a.__main__.criar_engine", proibido)
    monkeypatch.setattr("psycopg.connect", proibido)
    monkeypatch.setattr(config, "REPORTS_DIR", reports)

    assert main(["figuras"]) == 0

    gravadas = sorted((reports / "figuras").iterdir())
    assert [p.name for p in gravadas] == NOMES
    assert sorted(capsys.readouterr().out.split()) == [str(p) for p in gravadas]
    for caminho in gravadas:
        assert imread(caminho).std() > 0


def test_figuras_saem_com_150_dpi(reports: Path, desenhadas: list[Figure]) -> None:
    for caminho, fig in zip(gerar_todas(reports), desenhadas, strict=True):
        altura, largura = imread(caminho).shape[:2]
        assert (largura, altura) == pytest.approx(tuple(fig.get_size_inches() * 150), abs=1)


@pytest.mark.parametrize("nome", CSVS)
def test_csv_ausente_sai_com_1_e_cita_arquivo_e_comando(
    nome: str, reports: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (reports / nome).unlink()
    monkeypatch.setattr(config, "REPORTS_DIR", reports)

    assert main(["figuras"]) == 1

    erro = capsys.readouterr().err
    assert nome in erro
    assert f"python -m projeto_a {COMANDO[nome]}`" in erro
    assert not (reports / "figuras").exists()


def test_cortes_mostra_historico_alvo_e_papel(reports: Path, desenhadas: list[Figure]) -> None:
    figura_cortes(reports, reports)
    (ax,) = desenhadas[0].axes
    historico, alvo = (
        [(b.get_x(), b.get_x() + b.get_width()) for b in barras] for barras in ax.containers
    )
    assert historico == [(date2num(c.inicio_12m), date2num(c.data)) for c in CORTES]
    assert alvo == [(date2num(c.data), date2num(c.fim_alvo)) for c in CORTES]
    assert [t.get_text() for t in ax.get_yticklabels()] == [
        "31/05/2024\ntreino",
        "30/11/2024\ntreino",
        "31/05/2025\ntreino",
        "30/11/2025\nvalidação",
        "31/05/2026\nteste",
    ]
    assert [t.get_text() for t in desenhadas[0].legends[0].get_texts()] == [
        "Histórico (12 meses)",
        "Alvo (6 meses)",
    ]


def test_captura_mostra_os_tres_modelos_por_k_e_o_acaso(
    reports: Path, desenhadas: list[Figure]
) -> None:
    figura_captura(reports, reports)
    (ax,) = desenhadas[0].axes
    alturas = {b.get_label(): [round(r.get_height(), 6) for r in b] for b in ax.containers}
    assert alturas == {
        "Recência": [7, 13],
        "Regressão logística": [8, 15],
        "Gradient boosting": [9, 16],
    }
    # Cada barra fica no grupo do próprio k.
    for barras in ax.containers:
        assert [round(r.get_x() + r.get_width() / 2) for r in barras] == [0, 1]
    assert [t.get_text() for t in ax.get_xticklabels()] == ["5%", "10%"]
    (acaso,) = [c for c in ax.collections if isinstance(c, LineCollection)]
    assert acaso.get_label() == "Acaso"
    assert [s[0][1] for s in acaso.get_segments()] == [5, 10]


def test_calibracao_mostra_faixas_e_diagonal_sem_total_nem_suprimidos(
    reports: Path, desenhadas: list[Figure]
) -> None:
    figura_calibracao(reports, reports)
    eixos = desenhadas[0].axes
    esperado = {
        "Recência": [(20, 30), (60, 70)],
        "Regressão logística": [(10, 15)],
        "Gradient boosting": [(25, 35)],
    }
    assert {ax.get_title(loc="left"): pontos(ax.lines[1]) for ax in eixos} == esperado
    for ax in eixos:
        assert pontos(ax.lines[0]) == [(0, 0), (100, 100)]


def test_estabilidade_omite_o_teste_pendente(reports: Path, desenhadas: list[Figure]) -> None:
    figura_estabilidade(reports, reports)
    (ax,) = desenhadas[0].axes
    valores = {linha.get_label(): list(linha.get_ydata()) for linha in ax.lines}
    assert valores == {
        "Recência": [0.71, 0.72],
        "Regressão logística": [0.82],
        "Acaso (taxa de abandono)": [0.62, 0.61],
    }
    assert [t.get_text() for t in ax.get_xticklabels()] == [
        "31/05/2025\ntreino",
        "30/11/2025\nvalidação",
    ]


def test_km_mostra_ic_nos_quatro_horizontes_sem_grupos_suprimidos(
    reports: Path, desenhadas: list[Figure]
) -> None:
    figura_km(reports, reports)
    eixos = desenhadas[0].axes
    assert [ax.get_title(loc="left") for ax in eixos] == [
        "30 dias",
        "90 dias",
        "180 dias",
        "365 dias",
    ]
    assert [t.get_text() for t in eixos[0].get_yticklabels()] == ["Selic", "Renda+ e Educa+"]
    assert [pontos(ax.lines[0]) for ax in eixos] == [
        [(70, 0), (90, 1)],
        [(60, 0), (80, 1)],
        [(50, 0), (75, 1)],
        [(40, 0), (65, 1)],
    ]
    intervalos = [
        [tuple(round(float(x), 6) for x in s[:, 0]) for s in ax.collections[0].get_segments()]
        for ax in eixos
    ]
    assert intervalos == [
        [(68, 72), (88, 92)],
        [(57, 63), (77, 83)],
        [(46, 54), (71, 79)],
        [(35, 45), (60, 70)],
    ]


def test_km_sem_grupo_elegivel_indica_a_supressao(reports: Path, desenhadas: list[Figure]) -> None:
    (reports / "km_sobrevivencia.csv").write_text(
        "grupo,suprimido,tempo_dias,sobrevivencia,ic_inferior,ic_superior\n"
        "selic,True,,,,\nipca,True,,,,\n",
        encoding="utf-8",
    )
    assert figura_km(reports, reports).is_file()
    (ax,) = desenhadas[0].axes
    assert "Dados suprimidos" in ax.texts[0].get_text()
    assert not ax.lines
    assert not ax.collections


def test_titulos_e_eixos_em_portugues(reports: Path, desenhadas: list[Figure]) -> None:
    gerar_todas(reports)
    textos = []
    for fig in desenhadas:
        ax = fig.axes[0]
        textos.append(
            (
                fig.get_suptitle() or ax.get_title(loc="left"),
                fig.get_supxlabel() or ax.get_xlabel(),
                fig.get_supylabel() or ax.get_ylabel(),
            )
        )
    assert textos == [
        (
            "Desenho temporal: o que o modelo vê e o que ele prevê",
            "Fim do mês",
            "Corte e papel",
        ),
        (
            "Captura no teste: abandonos encontrados entre os contatados",
            "Parte da base contatada",
            "Abandonos capturados (%)",
        ),
        (
            "Calibração no teste, por décimo da base (tracejado: previsto = observado)",
            "Probabilidade média prevista (%)",
            "Abandono observado (%)",
        ),
        ("Estabilidade: PR-AUC em cada corte", "Corte e papel", "PR-AUC"),
        (
            "Tempo até a segunda compra: quem ainda não voltou a comprar, por primeiro título",
            "Sem nova compra (%); a faixa azul é o IC de 95%",
            "Primeiro título comprado",
        ),
    ]
