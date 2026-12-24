"""Figuras do README, geradas só a partir de `reports/*.csv` e de `CORTES`."""

from pathlib import Path

import matplotlib
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter, date2num
from matplotlib.figure import Figure

from projeto_a.cortes import CORTES

GERADORES = {
    "captura.csv": "avaliar-teste",
    "calibracao.csv": "avaliar-teste",
    "estabilidade.csv": "treinar",
    "km_sobrevivencia.csv": "hipoteses",
}
DPI = 150
AZUL, LARANJA, VERDE, AZUL_CLARO = "#257de0", "#f47230", "#00b894", "#84b9f3"
TINTA, CINZA, GRADE = "#191919", "#666666", "#e6e6e6"
ESTILO = {
    "font.size": 10,
    "text.color": TINTA,
    "axes.labelcolor": CINZA,
    "axes.edgecolor": "#cccccc",
    "axes.titlelocation": "left",
    "axes.titlesize": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "grid.color": GRADE,
    "grid.linewidth": 0.8,
    "xtick.color": CINZA,
    "ytick.color": CINZA,
    "legend.frameon": False,
}
MODELOS = {"recencia": ("Recência", LARANJA), "logistica": ("Regressão logística", AZUL)}
BOOSTING = ("Gradient boosting", VERDE)
PAPEIS = {"treino": "treino", "validacao": "validação", "teste": "teste"}
GRUPOS_KM = {
    "selic": "Selic",
    "ipca": "IPCA+",
    "prefixado": "Prefixado",
    "ntnb1": "Renda+ e Educa+",
    "multiplos": "Vários títulos",
    "outros": "Outros",
}


def _caminho(reports: Path, nome: str) -> Path:
    caminho = reports / nome
    if not caminho.is_file():
        raise FileNotFoundError(
            f"Falta {caminho}: rode `python -m projeto_a {GERADORES[nome]}` para gerá-lo."
        )
    return caminho


def _num(valor: float, casas: int = 1) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _salvar(fig: Figure, destino: Path, nome: str) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / nome
    fig.savefig(caminho, dpi=DPI)
    return caminho


@matplotlib.rc_context(ESTILO)
def figura_cortes(reports: Path, destino: Path) -> Path:
    fig = Figure(figsize=(9, 3.8), layout="constrained")
    ax = fig.subplots()
    cortes = [date2num(c.data) for c in CORTES]
    y = range(len(CORTES))
    for rotulo, cor, inicios, fins in (
        ("Histórico (12 meses)", AZUL, [date2num(c.inicio_12m) for c in CORTES], cortes),
        ("Alvo (6 meses)", LARANJA, cortes, [date2num(c.fim_alvo) for c in CORTES]),
    ):
        larguras = [fim - inicio for inicio, fim in zip(inicios, fins, strict=True)]
        # O contorno branco separa as duas barras, que se tocam na data do corte.
        ax.barh(y, larguras, left=inicios, height=0.4, color=cor, edgecolor="white", label=rotulo)
    ax.set_yticks(y, [f"{c.data:%d/%m/%Y}\n{PAPEIS[c.papel]}" for c in CORTES])
    ax.invert_yaxis()
    ax.set_xticks(
        sorted(
            {
                *cortes,
                *(date2num(c.inicio_12m) for c in CORTES),
                *(date2num(c.fim_alvo) for c in CORTES),
            }
        )
    )
    ax.xaxis.set_major_formatter(DateFormatter("%m/%Y"))
    ax.grid(axis="x")
    ax.set(xlabel="Fim do mês", ylabel="Corte e papel")
    ax.set_title("Desenho temporal: o que o modelo vê e o que ele prevê")
    fig.legend(loc="outside lower center", ncols=2)
    return _salvar(fig, destino, "cortes.png")


@matplotlib.rc_context(ESTILO)
def figura_captura(reports: Path, destino: Path) -> Path:
    captura = pd.read_csv(_caminho(reports, "captura.csv")).dropna(subset=["captura"])
    fig = Figure(figsize=(8, 4.4), layout="constrained")
    ax = fig.subplots()
    ks = sorted(captura["k"].unique())
    modelos = captura["modelo"].unique()
    largura = 0.8 / max(len(modelos), 1)
    for i, modelo in enumerate(modelos):
        serie = captura[captura["modelo"] == modelo]
        nome, cor = MODELOS.get(modelo, BOOSTING)
        x = [ks.index(k) + (i - (len(modelos) - 1) / 2) * largura for k in serie["k"]]
        valores = serie["captura"] * 100
        barras = ax.bar(x, valores, width=largura, color=cor, edgecolor="white", label=nome)
        ax.bar_label(barras, [_num(v) for v in valores], padding=2, fontsize=8.5)
    ax.hlines(
        [k * 100 for k in ks],
        [i - 0.45 for i in range(len(ks))],
        [i + 0.45 for i in range(len(ks))],
        color=TINTA,
        linestyle="--",
        linewidth=1.5,
        label="Acaso",
    )
    ax.set_xticks(range(len(ks)), [f"{k * 100:.0f}%" for k in ks])
    ax.grid(axis="y")
    ax.set(xlabel="Parte da base contatada", ylabel="Abandonos capturados (%)")
    ax.set_title("Captura no teste: abandonos encontrados entre os contatados")
    ax.legend(loc="upper left")
    return _salvar(fig, destino, "captura.png")


def _eixos(fig: Figure, linhas: int, colunas: int) -> list[Axes]:
    return list(fig.subplots(linhas, max(colunas, 1), sharex=True, sharey=True, squeeze=False).flat)


@matplotlib.rc_context(ESTILO)
def figura_calibracao(reports: Path, destino: Path) -> Path:
    tabela = pd.read_csv(_caminho(reports, "calibracao.csv"))
    modelos = tabela["modelo"].unique()
    faixas = tabela[(tabela["bin"].astype(str) != "todos") & ~tabela["suprimido"]]
    faixas = faixas.dropna(subset=["prob_media", "taxa_observada"])
    fig = Figure(figsize=(10, 4), layout="constrained")
    for ax, modelo in zip(_eixos(fig, 1, len(modelos)), modelos, strict=False):
        serie = faixas[faixas["modelo"] == modelo]
        nome, cor = MODELOS.get(modelo, BOOSTING)
        ax.plot([0, 100], [0, 100], color=CINZA, linestyle="--", linewidth=1.5)
        ax.plot(serie["prob_media"] * 100, serie["taxa_observada"] * 100, color=cor, marker="o")
        ax.set(xlim=(0, 100), ylim=(0, 100), aspect="equal", title=nome)
        ax.grid()
    fig.suptitle("Calibração no teste, por décimo da base (tracejado: previsto = observado)")
    fig.supxlabel("Probabilidade média prevista (%)", color=CINZA, fontsize=10)
    fig.supylabel("Abandono observado (%)", color=CINZA, fontsize=10)
    return _salvar(fig, destino, "calibracao.png")


@matplotlib.rc_context(ESTILO)
def figura_estabilidade(reports: Path, destino: Path) -> Path:
    tabela = pd.read_csv(_caminho(reports, "estabilidade.csv"), parse_dates=["corte"])
    tabela = tabela.dropna(subset=["pr_auc"])
    fig = Figure(figsize=(8, 4.2), layout="constrained")
    ax = fig.subplots()
    for modelo in tabela["modelo"].unique():
        serie = tabela[tabela["modelo"] == modelo]
        nome, cor = MODELOS.get(modelo, BOOSTING)
        ax.plot(serie["corte"], serie["pr_auc"], color=cor, linewidth=2, marker="o", label=nome)
    cortes = tabela.drop_duplicates("corte").dropna(subset=["taxa_base"])
    ax.plot(
        cortes["corte"],
        cortes["taxa_base"],
        color=CINZA,
        linestyle="--",
        linewidth=1.5,
        label="Acaso (taxa de abandono)",
    )
    ax.set_xticks(
        cortes["corte"],
        [
            f"{corte:%d/%m/%Y}\n{PAPEIS[papel]}"
            for corte, papel in zip(cortes["corte"], cortes["papel"], strict=True)
        ],
    )
    ax.yaxis.set_major_formatter(lambda valor, _: _num(valor, 2))
    ax.grid(axis="y")
    ax.set(xlabel="Corte e papel", ylabel="PR-AUC")
    ax.set_title("Estabilidade: PR-AUC em cada corte")
    fig.legend(loc="outside lower center", ncols=3)
    return _salvar(fig, destino, "estabilidade.png")


@matplotlib.rc_context(ESTILO)
def figura_km(reports: Path, destino: Path) -> Path:
    km = pd.read_csv(_caminho(reports, "km_sobrevivencia.csv"))
    km = km[~km["suprimido"]].dropna(subset=["sobrevivencia"])
    ordem = km.groupby("grupo")["sobrevivencia"].mean().sort_values().index.tolist()
    prazos = sorted(km["tempo_dias"].unique())
    fig = Figure(figsize=(9, 6.4), layout="constrained")
    fig.suptitle("Tempo até a segunda compra: quem ainda não voltou a comprar, por primeiro título")
    if not ordem:
        ax = fig.subplots()
        ax.set_axis_off()
        ax.text(
            0.5,
            0.5,
            "Dados suprimidos: todos os grupos têm menos de 100 investidores.",
            ha="center",
            transform=ax.transAxes,
        )
        return _salvar(fig, destino, "km.png")
    eixos = _eixos(fig, 2, (len(prazos) + 1) // 2)
    for ax, prazo in zip(eixos, prazos, strict=False):
        dados = km[km["tempo_dias"] == prazo]
        y = [ordem.index(grupo) for grupo in dados["grupo"]]
        ax.hlines(y, dados["ic_inferior"] * 100, dados["ic_superior"] * 100, color=AZUL_CLARO, lw=8)
        # Traço fino, não círculo: o IC é estreito e ficaria escondido embaixo do ponto.
        ax.plot(dados["sobrevivencia"] * 100, y, "|", color=TINTA, markersize=11)
        for yi, valor in zip(y, dados["sobrevivencia"] * 100, strict=True):
            ax.text(valor, yi + 0.25, _num(valor), ha="center", fontsize=9)
        ax.set(ylim=(-0.5, len(ordem) - 0.3), title=f"{prazo:.0f} dias")
        ax.grid(axis="x")
    eixos[0].set_yticks(range(len(ordem)), [GRUPOS_KM[grupo] for grupo in ordem])
    fig.supxlabel("Sem nova compra (%); a faixa azul é o IC de 95%", color=CINZA, fontsize=10)
    fig.supylabel("Primeiro título comprado", color=CINZA, fontsize=10)
    return _salvar(fig, destino, "km.png")


def gerar_todas(reports: Path) -> list[Path]:
    """Grava as cinco figuras em `reports/figuras/`, depois de conferir todos os CSVs."""
    for nome in GERADORES:
        _caminho(reports, nome)
    destino = reports / "figuras"
    figuras = (figura_cortes, figura_captura, figura_calibracao, figura_estabilidade, figura_km)
    return [figura(reports, destino) for figura in figuras]
