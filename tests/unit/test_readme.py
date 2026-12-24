"""DOC-01 a DOC-07: o README diz o que os CSVs dizem, na ordem da spec."""

import re
from datetime import timedelta
from pathlib import Path

import pandas as pd
import pytest

from projeto_a.config import RAIZ
from projeto_a.cortes import CORTES

REPORTS = RAIZ / "reports"
README = (RAIZ / "README.md").read_text(encoding="utf-8")
SECOES = [
    "Resumo executivo",
    "Desenho temporal",
    "Dados e amostra",
    "Resultados",
    "Limitações",
    "Como reproduzir",
    "Glossário",
    "Estrutura do repositório",
    "Licença",
]
NOMES = {"recencia": "a recência", "logistica": "a regressão logística"}
NUMERO = re.compile(r"(?<![\w.,])\d{1,3}(?:\.\d{3})+(?:,\d+)?|(?<![\w.,])\d+,\d+")
# Regras do projeto, e não resultados: tolerâncias, tamanho do download e exemplo do glossário.
REGRAS = {"0,05", "0,005", "1,7", "0,5"}


def num(valor: float, casas: int) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def secao(titulo: str) -> str:
    return README.split(f"\n## {titulo}\n", 1)[1].split("\n## ", 1)[0]


def nome(modelo: str) -> str:
    return NOMES.get(modelo, "o gradient boosting")


def faltas_no_resumo(texto: str, tabelas: dict[str, pd.DataFrame]) -> list[str]:
    """O que DOC-01 pede e `texto` não traz, segundo os CSVs."""
    validacao, metricas = tabelas["validacao"], tabelas["metricas"]
    escolhido = validacao.loc[validacao["escolhido"], "modelo"].item()
    # Se a recência é a escolhida, o concorrente é a melhor alternativa a ela na validação.
    concorrente = validacao.loc[validacao["concorrente"], "modelo"].item()
    pr_auc = metricas[metricas["metrica"] == "pr_auc"].set_index("modelo")["valor"]
    diferencas = tabelas["diferencas"]
    par = diferencas[(diferencas["metrica"] == "pr_auc") & diferencas["principal"]].iloc[0]
    assert par["par"] == f"{concorrente} - recencia"
    captura = tabelas["captura"].query("k == 0.1").set_index("modelo")["captura"]
    esperados = [
        f"escolhido, {nome(escolhido)}",
        f"{num(pr_auc[concorrente], 3)} n{nome(concorrente)}",
        f"{num(pr_auc['recencia'], 3)} na recência",
        f"diferença de {num(par['diferenca'], 3)}",
        f"95% de {num(par['ic_inf'], 3)} a {num(par['ic_sup'], 3)}",
        f"{num(captura[escolhido] * 100, 1)}%",
    ]
    if not par["ic_exclui_zero"]:
        esperados += ["inclui zero", "](#"]
    return [e for e in esperados if e not in texto]


def faltas_na_calibracao(texto: str, calibracao: pd.DataFrame, validacao: pd.DataFrame) -> list:
    """O que DOC-04 pede sobre a decisão na validação e o desvio observado no teste."""
    linha = validacao[validacao["escolhido"]].iloc[0]
    faixas = calibracao[(calibracao["modelo"] == linha["modelo"]) & (calibracao["bin"] != "todos")]
    maximo = faixas["diferenca"].abs().max()
    esperados = ["validação", "foi recalibrado" if linha["recalibrado"] else "não foi recalibrado"]
    if maximo > 0.05:
        esperados += ["passa de 0,05", num(maximo, 3).rstrip("0")]
    return [e for e in esperados if e not in texto]


def ler_tabelas() -> dict[str, pd.DataFrame]:
    return {
        "validacao": pd.read_csv(REPORTS / "validacao.csv"),
        "metricas": pd.read_csv(REPORTS / "metricas_teste.csv"),
        "diferencas": pd.read_csv(REPORTS / "diferencas_teste.csv"),
        "captura": pd.read_csv(REPORTS / "captura.csv"),
    }


def cenario(escolhido: str, concorrente: str, exclui_zero: bool) -> dict[str, pd.DataFrame]:
    modelos = ["recencia", "logistica", "hgb_31_0.1"]
    return {
        "validacao": pd.DataFrame(
            {
                "modelo": modelos,
                "escolhido": [m == escolhido for m in modelos],
                "concorrente": [m == concorrente for m in modelos],
            }
        ),
        "metricas": pd.DataFrame(
            {"modelo": modelos, "metrica": "pr_auc", "valor": [0.7, 0.701, 0.702]}
        ),
        "diferencas": pd.DataFrame(
            {
                "par": [f"{concorrente} - recencia"],
                "metrica": "pr_auc",
                "diferenca": 0.002,
                "ic_inf": -0.001,
                "ic_sup": 0.005,
                "ic_exclui_zero": exclui_zero,
                "principal": True,
            }
        ),
        "captura": pd.DataFrame({"modelo": modelos, "k": 0.1, "captura": [0.12, 0.13, 0.14]}),
    }


def test_primeiro_paragrafo_traz_o_resultado_principal() -> None:
    primeiro = next(p for p in README.split("\n\n") if p.strip() and not p.lstrip().startswith("#"))
    assert faltas_no_resumo(primeiro, ler_tabelas()) == []


def test_resumo_quando_a_recencia_vence_compara_a_alternativa_da_validacao() -> None:
    tabelas = cenario("recencia", "hgb_31_0.1", exclui_zero=False)
    certo = (
        "O modelo escolhido, a recência, empata com a alternativa: PR-AUC de 0,702 no gradient "
        "boosting e 0,700 na recência, diferença de 0,002, com IC de 95% de -0,001 a 0,005. O IC "
        "inclui zero ([por quê](#resultados)). Com 10% da base, alcança 12,0% dos abandonos."
    )
    assert faltas_no_resumo(certo, tabelas) == []
    # Captura do concorrente no lugar da do escolhido, e silêncio sobre o zero no intervalo.
    assert faltas_no_resumo(certo.replace("12,0%", "14,0%"), tabelas) == ["12,0%"]
    assert faltas_no_resumo(certo.replace("inclui zero", "é largo"), tabelas) == ["inclui zero"]
    assert "escolhido, a recência" in faltas_no_resumo(
        certo.replace("a recência, empata", "o gradient boosting, empata"), tabelas
    )


def test_calibracao_cita_a_decisao_da_validacao_e_o_desvio_do_teste() -> None:
    calibracao = pd.read_csv(REPORTS / "calibracao.csv")
    validacao = pd.read_csv(REPORTS / "validacao.csv")
    texto = secao("Resultados").split("### Calibração", 1)[1].split("\n### ", 1)[0]
    assert faltas_na_calibracao(texto, calibracao, validacao) == []
    limite = secao("Limitações")
    assert faltas_na_calibracao(limite, calibracao, validacao) == []


def test_desvio_de_004_na_validacao_e_008_no_teste_precisa_aparecer() -> None:
    validacao = pd.DataFrame({"modelo": ["logistica"], "escolhido": True, "recalibrado": False})
    calibracao = pd.DataFrame(
        {"modelo": "logistica", "bin": ["1", "2", "todos"], "diferenca": [0.01, -0.08, 0.0]}
    )
    certo = (
        "Na validação o desvio foi 0,04 e o modelo não foi recalibrado; no teste ele passa de "
        "0,05 e chega a 0,08."
    )
    assert faltas_na_calibracao(certo, calibracao, validacao) == []
    omisso = "Na validação o desvio foi 0,04 e o modelo não foi recalibrado."
    assert faltas_na_calibracao(omisso, calibracao, validacao) == ["passa de 0,05", "0,08"]


def test_secoes_na_ordem_da_spec() -> None:
    assert re.findall(r"^## (.+)$", README, flags=re.M) == SECOES


def subsecoes() -> list[str]:
    return [p for p in re.split(r"^#{2,3} ", README, flags=re.M)[1:] if NUMERO.search(p)]


@pytest.mark.parametrize("texto", subsecoes(), ids=lambda t: t.split("\n", 1)[0])
def test_cada_numero_esta_num_arquivo_citado_na_mesma_secao(texto: str) -> None:
    """Compara com o arquivo citado, arredondado às casas do README, como valor ou como %."""
    citados = {Path(c) for c in re.findall(r"\((reports/[\w.]+\.(?:csv|json))\)", texto)}
    assert citados
    valores = {
        float(v)
        for c in citados
        for v in re.findall(r"\d+(?:\.\d+)?", (RAIZ / c).read_text(encoding="utf-8"))
    }

    def existe(escrito: str) -> bool:
        casas = len(escrito.partition(",")[2])
        valor = float(escrito.replace(".", "").replace(",", "."))
        meia = 0.5 * 10**-casas + 1e-9
        return any(abs(v * escala - valor) <= meia for v in valores for escala in (1, 100))

    assert [n for n in NUMERO.findall(texto) if n not in REGRAS and not existe(n)] == []


def test_tabelas_dos_resultados_repetem_os_csvs() -> None:
    """Linha a linha: um número certo no lugar errado também é erro."""
    linhas = [
        [celula.strip(" *") for celula in linha.strip("|").split("|")]
        for linha in README.splitlines()
        if linha.startswith("|")
    ]
    rotulo = {"recencia": "Recência", "logistica": "Regressão logística"}

    def modelo(id_: str) -> str:
        return rotulo.get(id_, "Gradient boosting")

    def com_ic(tabela: pd.DataFrame, valor: str) -> list[str]:
        return [
            f"{num(li[valor], 3)} [{num(li['ic_inf'], 3)}; {num(li['ic_sup'], 3)}]".replace(
                "-", "−"
            )
            for _, li in tabela.set_index("metrica").loc[["pr_auc", "roc_auc", "brier"]].iterrows()
        ]

    esperadas = []
    metricas = pd.read_csv(REPORTS / "metricas_teste.csv")
    escolhido = pd.read_csv(REPORTS / "validacao.csv").query("escolhido")["modelo"].item()
    for id_, tabela in metricas.groupby("modelo"):
        marca = " (escolhida)" if id_ == escolhido else ""
        esperadas.append([modelo(id_) + marca, *com_ic(tabela, "valor")])
    for par, tabela in pd.read_csv(REPORTS / "diferencas_teste.csv").groupby("par"):
        a, b = par.split(" - ")
        marca = " (principal)" if tabela["principal"].all() else ""
        esperadas.append(
            [f"{modelo(a)} − {modelo(b).lower()}{marca}", *com_ic(tabela, "diferenca")]
        )
    captura = pd.read_csv(REPORTS / "captura.csv")
    for k, tabela in captura.groupby("k"):
        por_modelo = tabela.set_index("modelo")
        esperadas.append(
            [
                f"{k * 100:.0f}%",
                *(f"{num(v * 100, 1)}%" for v in por_modelo["captura"]),
                f"{num(por_modelo['teto'].iloc[0] * 100, 1)}%",
                num(por_modelo.loc[escolhido, "lift"], 2),
            ]
        )
    populacao = pd.read_csv(REPORTS / "populacao_cortes.csv").set_index("corte")
    papeis = {"validacao": "validação"}
    for c in CORTES:
        dia_seguinte = timedelta(days=1)
        linha = populacao.loc[str(c.data)]
        esperadas.append(
            [
                f"{c.data:%d/%m/%Y}",
                papeis.get(c.papel, c.papel),
                f"{c.inicio_12m + dia_seguinte:%d/%m/%Y} a {c.data:%d/%m/%Y}",
                f"{c.data + dia_seguinte:%d/%m/%Y} a {c.fim_alvo:%d/%m/%Y}",
                f"{linha['n_populacao']:,}".replace(",", "."),
                f"{num(linha['abandonos'] / linha['n_populacao'] * 100, 1)}%",
            ]
        )
    grupos = {
        "F": "Mulheres",
        "M": "Homens",
        "<25": "Menos de 25 anos",
        "25–34": "25 a 34 anos",
        "35–44": "35 a 44 anos",
        "45–59": "45 a 59 anos",
        "≥60": "60 anos ou mais",
        "ignorada": "Idade ignorada",
        "Ignorada": "Região ignorada",
    }
    for _, li in pd.read_csv(REPORTS / "auditoria.csv").iterrows():
        # AD-014 publica o gênero com 2 casas: em %, nenhuma.
        casas = 0 if li["dimensao"] == "genero" else 1
        colunas = ["taxa_base", "prob_media", "recall_top20"]
        valores = (
            ["suprimido"] * 5
            if li["suprimido"]
            else [
                f"{int(li['n']):,}".replace(",", "."),
                *(f"{num(li[c] * 100, casas)}%" for c in colunas),
                "sim" if li["relevante"] else "não",
            ]
        )
        esperadas.append([grupos.get(li["grupo"], li["grupo"]), *valores])
    assert [e for e in esperadas if e not in linhas] == []


def test_frases_dos_resultados_dizem_o_que_os_csvs_dizem() -> None:
    """Os números soltos no texto, cada um preso ao que ele descreve."""

    def pc(valor: float) -> str:
        return f"{num(valor * 100, 1)}%"

    canal = pd.read_csv(REPORTS / "hipotese_canal.csv").query("principal").iloc[0]
    assert canal["diff_pp"] > 0
    km = pd.read_csv(REPORTS / "km_sobrevivencia.csv").query("tempo_dias == 180")
    sem_compra = km.set_index("grupo")["sobrevivencia"].map(pc)
    auditoria = pd.read_csv(REPORTS / "auditoria.csv").query("not suprimido")
    relevantes = auditoria["relevante"].astype(bool).sum()
    alcance = auditoria.set_index("grupo")["recall_top20"].map(pc)
    homens, mulheres = (alcance[g].replace(",0%", "%") for g in "MF")
    assert (auditoria["diferenca"] > 0).all()
    maior = auditoria.loc[auditoria["diferenca"].abs().idxmax()]
    escolhido = pd.read_csv(REPORTS / "validacao.csv").query("escolhido")["modelo"].item()
    calibracao = pd.read_csv(REPORTS / "calibracao.csv")
    faixas = calibracao[(calibracao["modelo"] == escolhido) & (calibracao["bin"] != "todos")]
    fora = faixas.loc[faixas["diferenca"].abs() > 0.05, "bin"].astype(int).tolist()
    assert len(fora) == 2
    registro = pd.read_json(REPORTS / "teste_registro.json")["metricas_referencia"]
    primeira = {
        m["modelo"]: num(m["valor"], 3) for m in registro.iloc[0] if m["metrica"] == "pr_auc"
    }
    populacao = pd.read_csv(REPORTS / "populacao_cortes.csv").query("papel == 'teste'").iloc[0]
    tempos = pd.read_csv(REPORTS / "tempos.csv").set_index("etapa")["segundos"]
    maiores = tempos.drop("total_sem_download").nlargest(2)
    esperadas = {
        "Resumo executivo": ["mas o IC dele exclui zero"],
        "Resultados": [
            "Quem compra mais pelo homebroker, o canal das corretoras, para mais do que quem "
            f"compra pelo site do Tesouro: {pc(canal['taxa_homebroker'])} contra "
            f"{pc(canal['taxa_site'])}",
            "isso não prova que o canal causa a diferença",
            f"Depois de 180 dias, {sem_compra['ntnb1']} de quem começou por Renda+ ou Educa+",
            f"contra {sem_compra['prefixado']} no Prefixado, {sem_compra['ipca']} no IPCA+, "
            f"{sem_compra['multiplos']} em quem começou com vários títulos e "
            f"{sem_compra['selic']} no Selic",
            f"em {relevantes} dos {len(auditoria)} grupos publicados",
            f"superestima o abandono nos {len(auditoria)} grupos publicados, como no total",
            f"O maior desvio, {num(maior['diferenca'], 3)}, é o de quem não tem idade informada",
            f"alcança {homens} dos homens que param e {mulheres} das mulheres; "
            f"{alcance['<25']} dos menores de 25 anos e {alcance['≥60']} de quem tem 60 ou mais",
            f"passa de 0,05 nos décimos {fora[0]} e {fora[1]}",
        ],
        "Limitações": [
            f"o PR-AUC foi {primeira['logistica']} na regressão logística e "
            f"{primeira['recencia']} na recência: a vantagem aparece nas duas",
            "**Um só semestre.** O IC mede a variação entre investidores, não entre semestres.",
            f"no teste, {pc(populacao['taxa_abandono_sem_cadastro'])}, contra "
            f"{pc(populacao['taxa_abandono'])} dos demais",
        ],
        "Como reproduzir": [
            f"levaram {num(tempos['total_sem_download'], 1)} segundos",
            f"As mais longas foram `{maiores.index[0]}`, com {num(maiores.iloc[0], 1)}, e "
            f"`{maiores.index[1]}`, com {num(maiores.iloc[1], 1)}",
        ],
    }
    assert [f for s, frases in esperadas.items() for f in frases if f not in secao(s)] == []


def test_imagens_citadas_existem_e_sao_as_cinco() -> None:
    imagens = re.findall(r"!\[([^\]]+)\]\((reports/figuras/[\w-]+\.png)\)", README)
    assert sorted(Path(caminho).stem for _, caminho in imagens) == [
        "calibracao",
        "captura",
        "cortes",
        "estabilidade",
        "km",
    ]
    assert all((RAIZ / caminho).is_file() for _, caminho in imagens)


def test_caminhos_citados_existem() -> None:
    caminhos = re.findall(r"\]\((?!https?:|#)([^)]+)\)", README)
    assert caminhos
    assert [c for c in caminhos if not (RAIZ / c).exists()] == []


def test_limitacoes_da_spec() -> None:
    texto = secao("Limitações")
    entradas = pd.read_json(REPORTS / "teste_registro.json")
    meses = entradas["contexto"].iloc[-1]["meses_historico_vencimentos"]
    assert len(entradas) == 2
    for trecho in (
        "dia da extração",
        f"os mesmos {meses} meses de compras",
        "Vencimento sem recompra",
        "Janela de 6 meses",
        "Só códigos com cadastro",
        "Amostra de 10%",
        "Código de compra inferido",
        "Sem relação causal",
        "**Duas avaliações no teste.**",
        "decidida depois de o primeiro resultado ser conhecido",
        "**Nenhum mês do teste é inédito.**",
        "só os valores positivos",
        "menos de 100 investidores",
        "não tem nenhuma linha em julho de 2026",
    ):
        assert trecho in texto


def test_glossario_explica_os_termos_da_spec() -> None:
    termos = re.findall(r"^- \*\*(.+?):\*\* \S", secao("Glossário"), flags=re.M)
    assert termos == [
        "PR-AUC",
        "ROC-AUC",
        "Brier",
        "Calibração",
        "Captura",
        "Lift",
        "Intervalo de confiança (IC)",
        "Bootstrap",
        "Corte",
        "Vazamento",
        "Kaplan-Meier",
        "Log-rank",
    ]


def test_como_reproduzir_tem_requisitos_comandos_e_contexto() -> None:
    texto = secao("Como reproduzir")
    for trecho in (
        "Python 3.12",
        "[uv]",
        "PostgreSQL 16 ou mais recente",
        "`DATABASE_URL`",
        "`make all`",
        "reports/tempos.csv",
        "reports/manifest_dados.json",
        "reports/teste_registro.json",
        "da carga, da base e da modelagem",
        "`atol=1e-4`, `rtol=0`",
        "exatamente igual",
        "projeto_a all --sem-download",
        "projeto_a all --nova-avaliacao",
        "`456c001`",
        "`c213082`",
        "Datas de execução, documentação e figuras não mudam a identidade",
    ):
        assert trecho in texto


def test_licenca_dos_dados_e_do_codigo() -> None:
    texto = secao("Licença")
    for trecho in (
        "Contém informações de [Investidores do Tesouro Direto]",
        "[Operações do Tesouro Direto]",
        "disponibilizadas aqui sob a [Open Database License (ODbL)]",
        "seção 4.3",
        "O código deste repositório é o método",
        "seção 4.6(b)",
        "[MIT](LICENSE)",
    ):
        assert trecho in texto
    assert (RAIZ / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
