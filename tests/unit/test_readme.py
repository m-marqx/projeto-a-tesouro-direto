"""DOC-01 a DOC-07: o README diz o que os CSVs dizem, na ordem da spec."""

import json
import re
from datetime import date, timedelta
from math import ceil
from pathlib import Path

import pandas as pd
import pytest

from projeto_a.config import RAIZ
from projeto_a.cortes import CORTE_TESTE, CORTES
from projeto_a.sensibilidade import montar_janelas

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
METRICAS_VALIDACAO = ("pr_auc", "roc_auc", "brier", "captura_10")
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


def test_resultados_na_ordem_da_spec() -> None:
    titulos = re.findall(r"^### ([^:\n]+)", secao("Resultados"), flags=re.M)
    assert titulos == [
        "Comparação dos modelos",
        "Captura",
        "Calibração",
        "Estabilidade",
        "O que pesa na previsão",
        "Auditoria",
        "Hipóteses",
        "Sensibilidade da janela",
    ]


def existe(escrito: str, valores: set[float]) -> bool:
    casas = len(escrito.partition(",")[2])
    valor = float(escrito.replace(".", "").replace(",", "."))
    meia = 0.5 * 10**-casas + 1e-9
    return any(abs(v * escala - valor) <= meia for v in valores for escala in (1, 100))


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

    soltos = [n for n in NUMERO.findall(texto) if n not in REGRAS and not existe(n, valores)]
    assert soltos == []


def test_busca_de_numeros_acha_e_recusa() -> None:
    """Sem isto, uma expressão que nada acha deixaria o teste acima sem casos."""
    achados = NUMERO.findall("São 1.234 casos, 56,7% deles, em 31/12/2025")
    assert achados == ["1.234", "56,7"]
    assert all(existe(n, {1234.0, 0.5671}) for n in achados)
    assert not any(existe(n, {1235.0, 0.5681}) for n in achados)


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

    def milhar(valor: float) -> str:
        return f"{int(valor):,}".replace(",", ".")

    canais = pd.read_csv(REPORTS / "hipotese_canal.csv")
    outros = [num(v, 1) for v in canais.query("not principal")["diff_pp"]]
    canal = canais.query("principal").iloc[0]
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
    cortes = pd.read_csv(REPORTS / "populacao_cortes.csv").set_index("papel")
    populacao = cortes.loc["teste"]
    taxas = (
        f"{pc(populacao['taxa_abandono'])} contra {pc(cortes.loc['validacao', 'taxa_abandono'])}"
    )
    assert populacao["taxa_abandono_sem_cadastro"] < populacao["taxa_abandono"]
    captura = pd.read_csv(REPORTS / "captura.csv").query("k == 0.1").set_index("modelo")
    na_validacao = pd.read_csv(REPORTS / "validacao.csv").set_index("modelo")
    pr_auc = {m: num(v, 3) for m, v in na_validacao["pr_auc"].items()}
    melhor = num(na_validacao["pr_auc"].max(), 3)
    antes = na_validacao["roc_auc"]
    depois = (
        pd.read_csv(REPORTS / "metricas_teste.csv")
        .query("metrica == 'roc_auc'")
        .set_index("modelo")["valor"]
    )
    total = calibracao[(calibracao["modelo"] == escolhido) & (calibracao["bin"] == "todos")].iloc[0]
    assert (faixas["diferenca"] > 0).all()
    peso = pd.read_csv(REPORTS / "importancia.csv")["queda_media"].max()
    arquivos = len(pd.read_json(REPORTS / "manifest_dados.json"))
    carga = pd.read_csv(REPORTS / "qualidade_carga.csv").set_index(["checagem", "chave"])
    ligacao = carga.loc["cobertura_ligacao_pct"]
    por_corte = ligacao.drop("total")["valor"].astype(float)
    codigos = int(ligacao.loc["total", "detalhe"].split()[2])
    compra = carga.loc[("codigo_compra_mais_caro", "C")]
    pares = milhar(compra["detalhe"].split()[0])
    contextos = pd.read_json(REPORTS / "teste_registro.json")["contexto"]
    assert len(contextos) == 2
    primeiro, ultimo = ("/".join(reversed(c["cortes"][-1]["data"].split("-"))) for c in contextos)
    tempos = pd.read_csv(REPORTS / "tempos.csv").set_index("etapa")["segundos"]
    maiores = tempos.drop("total_sem_download").nlargest(2)
    esperadas = {
        "Resumo executivo": [
            "mas o IC dele exclui zero",
            "Esta é a segunda avaliação no teste, e a primeira já tinha usado os mesmos meses",
            f"{pc(captura.loc[escolhido, 'captura'])} dos abandonos contra "
            f"{pc(captura.loc['recencia', 'captura'])}",
            f"nenhum método alcançaria mais do que {pc(captura['teto'].iloc[0])} deles",
            "porque as probabilidades saem altas demais",
        ],
        "Desenho temporal": [
            "depois dele nada no modelo é ajustado",
            "Esta é a segunda ([limitações](#limitações))",
        ],
        "Dados e amostra": [
            f"lista os {arquivos} arquivos usados",
            f"São {milhar(codigos)} investidores com operações",
            f"{num(float(ligacao.loc['total', 'valor']), 1)}% dos códigos com operações existem",
            f"são de {num(por_corte.min(), 1)}% a {num(por_corte.max(), 1)}%",
            f"em {pc(float(compra['valor']))} de {pares} comparações",
        ],
        "Resultados": [
            f"o melhor gradient boosting teve PR-AUC de {melhor}, a regressão logística "
            f"{pr_auc['logistica']} e a recência {pr_auc['recencia']}",
            f"{pc(captura.loc[escolhido, 'precisao'])} das pessoas da lista",
            f"prevê {pc(total['prob_media'])} de abandono no teste, e o observado foi "
            f"{pc(total['taxa_observada'])}",
            "Ela prevê a mais em todos os décimos",
            f"mais baixo do que na validação ({taxas})",
            f"de {num(antes['logistica'], 3)} para {num(depois['logistica'], 3)} na regressão "
            f"logística e de {num(antes['recencia'], 3)} para {num(depois['recencia'], 3)} na "
            "recência",
            f"Embaralhar a primeira derruba o PR-AUC em {num(peso, 3)}",
            "Gênero e idade não entram no modelo",
            "mas a UF, que a define, entra",
            f"um grupo de {milhar(maior['n'])} investidores",
            f"A diferença é de {num(canal['diff_pp'], 1)} pontos percentuais, com IC de 95% de "
            f"{num(canal['ci_low_pp'], 1)} a {num(canal['ci_high_pp'], 1)}",
            f"com {outros[0]} e {outros[1]} pontos",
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
            f"A primeira usou o corte de {primeiro}",
            "não tem nenhuma linha em julho de 2026",
            f"o corte de teste passou para {ultimo}",
            "Julho de 2026 continua faltando na fonte, mas agora fica fora de todos os cortes.",
            "A troca foi decidida depois de o primeiro resultado ser conhecido.",
            "**Nenhum mês do teste é inédito.** De janeiro a maio de 2026 são meses que já tinham "
            "sido usados para escolher e calibrar o modelo da primeira avaliação, e junho fazia "
            "parte do primeiro teste.",
            "**As duas avaliações não se comparam direto.**",
            "**Probabilidades altas demais.**",
            "Quem não tem cadastro fica fora do modelo e abandona menos",
            f"o PR-AUC foi {primeira['logistica']} na regressão logística e "
            f"{primeira['recencia']} na recência: a vantagem aparece nas duas",
            "**Um só semestre.** O IC mede a variação entre investidores, não entre semestres.",
            f"no teste, {pc(populacao['taxa_abandono_sem_cadastro'])}, contra "
            f"{pc(populacao['taxa_abandono'])} dos demais",
        ],
        "Como reproduzir": [
            f"levaram {num(tempos['total_sem_download'], 1)} segundos (menos de "
            f"{ceil(tempos['total_sem_download'] / 60)} minutos)",
            "treino, escolha e avaliação rodaram num só comando, com a mesma regra de escolha",
            f"As mais longas foram `{maiores.index[0]}`, com {num(maiores.iloc[0], 1)}, e "
            f"`{maiores.index[1]}`, com {num(maiores.iloc[1], 1)}",
        ],
    }
    assert [f for s, frases in esperadas.items() for f in frases if f not in secao(s)] == []


def test_sensibilidade_repete_o_csv_e_declara_a_sobreposicao() -> None:
    texto = secao("Resultados").split("### Sensibilidade da janela", 1)[1]
    tabela = pd.read_csv(REPORTS / "sensibilidade_janela.csv")
    contexto = pd.read_json(REPORTS / "teste_registro.json")["contexto"].iloc[-1]
    levado = next(m for m in contexto["modelos"] if m.startswith("hgb"))
    janelas = montar_janelas(CORTE_TESTE, date.fromisoformat(contexto["inicio_cobertura"]))
    assert len(tabela) == 18
    for janela, (meses, linhas) in zip(janelas, tabela.groupby("janela_meses"), strict=True):
        pr_auc = linhas.set_index("modelo")["pr_auc"]
        fim = date.fromisoformat(linhas["fim_alvo"].iloc[0])
        assert (meses, fim) == (janela.meses, janela.validacao.fim_alvo)
        assert pr_auc["logistica"] > pr_auc["recencia"]
        celulas = [
            f"{meses} meses",
            f"{fim:%d/%m/%Y}",
            str(linhas["cortes_de_treino"].iloc[0].count(";") + 1),
            f"{num(linhas['taxa_base'].iloc[0] * 100, 1)}%",
            *(num(pr_auc[m], 3) for m in ("recencia", "logistica", levado)),
        ]
        assert f"| {' | '.join(celulas)} |" in texto

    doze, teste = janelas[-1], CORTES[-1]
    dia_seguinte = timedelta(days=1)
    assert tabela.groupby("janela_meses")["sobrepoe_teste"].all().tolist() == [False, False, True]
    n = f"{tabela['n'].iloc[0]:,}".replace(",", ".")
    for trecho in (
        f"os mesmos {n} investidores e as mesmas variáveis",
        "A comparação é descritiva",
        "o corte de teste não foi pontuado",
        "**O alvo de 12 meses contém todo o período do alvo de teste.** O primeiro vai de "
        f"{doze.validacao.data + dia_seguinte:%d/%m/%Y} a {doze.validacao.fim_alvo:%d/%m/%Y}, e o "
        f"segundo, de {teste.data + dia_seguinte:%d/%m/%Y} a {teste.fim_alvo:%d/%m/%Y}.",
        "não confirma o resultado do teste de forma independente",
        "**12 meses usa dois cortes de treino, e não três.**",
        "tem o mesmo sentido nas três janelas",
        "O alvo de 12 meses do corte de 31/12/2024 só termina depois do corte de validação",
        "As seis linhas de 6 meses reproduzem as da validação.",
    ):
        assert trecho in texto
    assert not re.search(r"melhor|pior|vence|ideal|recomend", texto, flags=re.I)


def test_seis_meses_da_sensibilidade_sao_os_da_validacao() -> None:
    seis = pd.read_csv(REPORTS / "sensibilidade_janela.csv").query("janela_meses == 6")
    validacao = pd.read_csv(REPORTS / "validacao.csv")
    comuns = ["modelo", "cortes_de_treino", "n", "taxa_base", *METRICAS_VALIDACAO]
    exatas, decimais = comuns[:3], comuns[3:]
    assert seis[exatas].to_numpy().tolist() == validacao[exatas].to_numpy().tolist()
    assert seis[decimais].to_numpy() == pytest.approx(
        validacao[decimais].to_numpy(), abs=1e-4, rel=0
    )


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


def test_rotina_mensal_explica_o_comando_os_agendamentos_e_a_lacuna() -> None:
    texto = secao("Como reproduzir").split("\n### Atualizar o risco todo mês\n", 1)[1]
    for trecho in (
        "dá a cada pessoa física da amostra que comprou nos últimos 12 meses a probabilidade",
        "um decil de risco (10 é o maior)",
        "\n0 3 10 * * cd /caminho/previsao-abandono-tesouro-direto"
        " && uv run python -m projeto_a atualizar\n",
        "9h do dia 10 em GMT, o padrão de `cron.timezone`, ou 6h em Brasília",
        "Até o corte de junho de 2027, esse mês está no histórico",
        "Qualquer outro mês vazio interrompe a execução.",
        "Agendador de Tarefas",
        "crontab",
        "shared_preload_libraries = 'pg_cron'",
        "cron.database_name",
        "CREATE EXTENSION pg_cron",
        "algumas horas antes",
        "só `atualizar` confirma um lote",
        "julho de 2026",
    ):
        assert trecho in texto, trecho


def test_horario_da_agenda_no_readme_e_o_do_sql() -> None:
    agenda = (RAIZ / "sql/900_agenda.sql").read_text(encoding="utf-8")
    assert "'0 9 10 * *'" in agenda
    assert "9h do dia 10 em GMT" in README


def test_api_no_readme_traz_o_comando_o_exemplo_e_o_aviso() -> None:
    texto = secao("Como reproduzir").split("\n### Consultar o risco por HTTP\n", 1)[1]
    for trecho in (
        "\nuv run --project api --env-file .env uvicorn --app-dir api --factory "
        "risco_api:criar_app --no-access-log\n",
        "precisa de um `atualizar` concluído: antes disso, responde 503",
        "aqui com valores inventados",
        "| 200 | O código tem risco calculado |",
        "`decil` vai de 1 a 10, e 10 é o maior risco.",
        "Nenhum campo do cadastro é devolvido.",
        "| 404 | O código não está na tabela. A mensagem é sempre a mesma e não diz se ele existe "
        "na base completa |",
        "| 422 | O código não tem só algarismos ou passa de 12. O banco não é consultado |",
        "| 503 | O banco está fora do ar ou a tabela ainda não existe |",
        "abra `http://127.0.0.1:8000/risco/",
        "**Só para demonstração local.** A API não tem autenticação e mostra o risco de uma pessoa "
        "a quem souber o código.",
        "O comando atende só em `127.0.0.1`, o próprio computador: não troque o endereço nem a "
        "publique na internet.",
        "O `--no-access-log` evita que os códigos consultados fiquem no log.",
    ):
        assert trecho in texto, trecho
    exemplo = json.loads(texto.split("```json\n", 1)[1].split("```", 1)[0])
    assert list(exemplo) == ["codigo", "corte", "probabilidade", "decil", "versao_modelo"]
    assert f"risco/{exemplo['codigo']}`" in texto
