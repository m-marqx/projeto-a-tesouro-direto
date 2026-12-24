"""Gerador de ZIPs sintéticos no formato do Tesouro Transparente. Nenhum dado é real."""

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from random import Random
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from projeto_a.amostra import na_amostra
from projeto_a.config import DATASET_CADASTRO, DATASET_OPERACOES
from projeto_a.cortes import fim_do_mes
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES
from projeto_a.download import MANIFEST, ItemManifest, gravar_manifest, sha256_arquivo

Linha = list[str]
Lote = dict[str, list[Linha]]


def operacao(
    codigo: str = "3",
    data: str = "13/12/2025",
    titulo: str = "Tesouro Prefixado",
    vencimento: str = "01/01/2029",
    quantidade: str = "1,00",
    valor_titulo: str = "900,00",
    valor_operacao: str = "900,00",
    tipo: str = "C",
    canal: str = "S",
) -> Linha:
    return [
        codigo, data, titulo, vencimento, quantidade, valor_titulo, valor_operacao, tipo, canal,
    ]  # fmt: skip


def investidor(
    codigo: str = "3",
    adesao: str = "10/02/2020",
    estado_civil: str = "Solteiro(a)",
    genero: str = "F",
    profissao: str = "PROFISSAO SINTETICA",
    idade: str = "045",
    uf: str = "SP",
    cidade: str = "SÃO PAULO",
    pais: str = "BRASIL",
    situacao: str = "A",
    operou: str = "S",
) -> Linha:
    return [
        codigo, adesao, estado_civil, genero, profissao, idade, uf, cidade, pais, situacao, operou,
    ]  # fmt: skip


def empresa(codigo: str) -> Linha:
    """Linha de pessoa jurídica: adesão em 1900, gênero N e profissão "Não se aplica"."""
    return investidor(codigo, "01/01/1900", genero="N", profissao="Não se aplica")


def csv_bytes(
    cabecalho: Sequence[str],
    linhas: Iterable[Linha],
    codificacao: str = "utf-8",
    fim_de_linha: str = "\r\n",
) -> bytes:
    todas = [cabecalho, *linhas]
    return "".join(";".join(linha) + fim_de_linha for linha in todas).encode(codificacao)


def gravar_zip(caminho: Path, membros: Mapping[str, bytes]) -> Path:
    """Grava o ZIP com data fixa nos membros: mesmo conteúdo, mesmo sha256."""
    with ZipFile(caminho, "w") as pacote:
        for nome, conteudo in membros.items():
            pacote.writestr(ZipInfo(nome), conteudo, ZIP_DEFLATED)
    return caminho


def codigos_na_amostra(quantidade: int, pct: int = 10) -> list[str]:
    codigos: list[str] = []
    numero = 1
    while len(codigos) < quantidade:
        if na_amostra(str(numero), pct):
            codigos.append(str(numero))
        numero += 1
    return codigos


def operacoes_padrao() -> Lote:
    """Passa em todas as checagens: 120 pares C/V e operações em todo mês até 2026-11-30."""
    codigos = codigos_na_amostra(120)
    pares = []
    for i, codigo in enumerate(codigos):
        dia = f"{date(2023, 1, 2) + timedelta(days=3 * i):%d/%m/%Y}"
        pares += [
            operacao(codigo, dia, valor_titulo="910,00", tipo="C"),
            operacao(codigo, dia, valor_titulo="900,00", tipo="V"),
        ]

    def por_mes(ano: int, meses: int, titulo: str, **campos: str) -> list[Linha]:
        dias = [f"{fim_do_mes(date(ano, 1, 31), i):%d/%m/%Y}" for i in range(meses)]
        return [
            operacao(codigo, dias[i % meses], titulo, **campos) for i, codigo in enumerate(codigos)
        ]

    return {
        "2023": pares,
        "2024": por_mes(2024, 12, "Tesouro IPCA+"),
        "2025": por_mes(2025, 12, "Tesouro Selic", valor_titulo="0,00"),
        "2026": por_mes(2026, 11, "Tesouro RendA+ Aposentadoria Extra"),
    }


def cadastro_padrao() -> Lote:
    """Um arquivo por período, com todos os códigos de `operacoes_padrao` cadastrados."""
    periodos = ["até 2017", *(f"de {ano}" for ano in range(2018, 2027))]
    lote: Lote = {periodo: [] for periodo in periodos}
    for i, codigo in enumerate(codigos_na_amostra(120)):
        ano = 2017 + i % len(periodos)
        lote[periodos[i % len(periodos)]].append(investidor(codigo, f"10/02/{ano}"))
    return lote


def ate_janeiro_de_2027(operacoes: Lote, cadastro: Lote) -> tuple[Lote, Lote]:
    """O mesmo lote depois da virada do ano, com um arquivo de 2027 em cada base.

    Os primeiros 120 investidores do cadastro compram em 30/12/2026 e em 29/01/2027, os últimos
    dias com operação de cada mês.
    """
    codigos = [linha[0] for linhas in cadastro.values() for linha in linhas][:120]
    return (
        operacoes
        | {
            "2026": [*operacoes["2026"], *(operacao(codigo, "30/12/2026") for codigo in codigos)],
            "2027": [operacao(codigo, "29/01/2027") for codigo in codigos],
        },
        cadastro | {"de 2027": [investidor("9", "10/01/2027")]},
    )


def gravar_lote(
    raw_dir: Path,
    operacoes: Lote | None = None,
    cadastro: Lote | None = None,
    *,
    com_manifest: bool = True,
    hash_invalido: str | None = None,
    renomear: Mapping[str, str] | None = None,
) -> list[ItemManifest]:
    """Grava os ZIPs e o manifest.json no formato de `baixar`.

    Omitir um ano de `operacoes` gera o lote com ano ausente. `hash_invalido` é o nome do ZIP
    cujo sha256 sai errado no manifest. `renomear` troca o nome de um ZIP sem mudar o recurso.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    itens = []
    for dataset, base, rotulo, cabecalho, lote in (
        (
            DATASET_CADASTRO,
            "investidorestesourodireto",
            "Investidores do Tesouro Direto",
            CABECALHO_INVESTIDORES,
            cadastro_padrao() if cadastro is None else cadastro,
        ),
        (
            DATASET_OPERACOES,
            "operacoestesourodireto",
            "Operações do Tesouro Direto",
            CABECALHO_OPERACOES,
            operacoes_padrao() if operacoes is None else operacoes,
        ),
    ):
        for periodo, linhas in lote.items():
            sufixo = periodo.removeprefix("de ").replace("até ", "ate")
            nome = f"{base}{sufixo}"
            caminho = gravar_zip(
                raw_dir / (renomear or {}).get(f"{nome}.zip", f"{nome}.zip"),
                {f"{nome}.csv": csv_bytes(cabecalho, linhas)},
            )
            itens.append(
                ItemManifest(
                    dataset=dataset,
                    id=f"id-{nome}",
                    nome=f"{rotulo} {periodo if ' ' in periodo else f'de {periodo}'}",
                    url=f"http://localhost/{caminho.name}",
                    size=caminho.stat().st_size,
                    last_modified="2026-12-05T13:00:00",
                    sha256="0" * 64 if caminho.name == hash_invalido else sha256_arquivo(caminho),
                )
            )
    if com_manifest:
        gravar_manifest(itens, raw_dir / MANIFEST)
    return itens


def cenario_populacao() -> tuple[list[Linha], list[Linha]]:
    """Operações e cadastro dos 6 investidores do corte 2023-12-31, um por caso da spec.

    O alvo desse corte cobre (2023-12-31, 2024-06-30].
    """
    operacoes = [
        operacao("no_corte", "31/12/2023"),
        operacao("dia_seguinte", "31/12/2023"),
        operacao("dia_seguinte", "01/01/2024"),
        operacao("fim_do_alvo", "31/12/2023"),
        operacao("fim_do_alvo", "30/06/2024"),
        operacao("depois_do_alvo", "31/12/2023"),
        operacao("depois_do_alvo", "01/07/2024"),
        operacao("sem_cadastro", "31/12/2023"),
        operacao("pj", "31/12/2023"),
    ]
    cadastro = [
        investidor(codigo)
        for codigo in ("no_corte", "dia_seguinte", "fim_do_alvo", "depois_do_alvo")
    ]
    return operacoes, [*cadastro, empresa("pj")]


def cenario_vazamento(
    cortes: Iterable[tuple[date, date]],
) -> tuple[list[Linha], list[Linha]]:
    """Para cada (corte, fim do alvo), eventos até o corte e outros já no dia seguinte.

    Uma variável que leia um dia além do corte muda de valor em algum destes investidores.
    """

    def br(dia: date) -> str:
        return f"{dia:%d/%m/%Y}"

    operacoes, cadastro = [], [investidor("ativo"), investidor("vendedor"), investidor("parou")]
    for i, (corte, fim_alvo) in enumerate(cortes):
        antes, no_corte, depois = (br(corte + timedelta(days=d)) for d in (-10, 0, 1))
        vence = br(fim_alvo)
        novo = f"novo{i}"
        operacoes += [
            # Compra outra família, em outro canal e mais, de um título que vence na janela.
            operacao("ativo", antes, "Tesouro Prefixado", vence, valor_operacao="100,00"),
            operacao("ativo", depois, "Tesouro IPCA+", vence, valor_operacao="900,00", canal="H"),
            # Vende no dia seguinte parte do que comprou, e só então volta a comprar.
            operacao("vendedor", no_corte, "Tesouro Selic", vence, valor_operacao="80,00"),
            operacao("vendedor", depois, "Tesouro Selic", vence, tipo="V", valor_operacao="30,00"),
            operacao("vendedor", br(fim_alvo), "Tesouro Educa+", valor_operacao="10,00"),
            operacao(novo, antes, "Tesouro IPCA+", vence, valor_operacao="70,00"),
        ]
        cadastro += [
            investidor("ativo", no_corte, uf="RJ"),
            investidor("ativo", depois, uf="AC"),
            investidor(novo, depois, uf="BA", profissao="ATOR"),
        ]
        if i == 0:
            operacoes.append(operacao("parou", no_corte, valor_operacao="60,00"))
    return operacoes, cadastro


def cenario_volumoso(quantidade: int = 3000) -> tuple[Lote, Lote]:
    """Lotes de 2023 a 2026 em que quem está parado há mais tempo tende a não voltar.

    Cada investidor compra em parte dos meses e pode parar de vez depois de cada compra. Metade
    aderiu a partir de 2023. Todos os códigos ficam na amostra de 10%.
    """
    sorteio = Random(42)
    titulos = (
        ("Tesouro Selic", "01/03/2029"),
        ("Tesouro IPCA+", "15/08/2026"),
        ("Tesouro Prefixado", "01/01/2027"),
        ("Tesouro RendA+ Aposentadoria Extra", "15/12/2049"),
    )
    periodos = ["até 2017", *(f"de {ano}" for ano in range(2018, 2027))]
    operacoes: Lote = {str(ano): [] for ano in range(2023, 2027)}
    cadastro: Lote = {periodo: [] for periodo in periodos}
    for i, codigo in enumerate(codigos_na_amostra(quantidade)):
        adesao = date(
            sorteio.randint(2023, 2026) if i % 2 else sorteio.randint(2016, 2022),
            sorteio.randint(1, 5),
            sorteio.randint(1, 28),
        )
        cadastro[periodos[max(adesao.year, 2017) - 2017]].append(
            investidor(
                codigo,
                f"{adesao:%d/%m/%Y}",
                genero=sorteio.choice("MF"),
                profissao=sorteio.choices(("Médico", "Professor", "Ator"), (60, 38, 2))[0],
                idade=f"{sorteio.randint(18, 80):03d}",
                uf=sorteio.choices(("SP", "RJ", "BA", "RS", "GO", "AM"), (40, 20, 15, 14, 10, 1))[
                    0
                ],
            )
        )
        titulo, vencimento = sorteio.choices(titulos, (40, 30, 20, 10))[0]
        frequencia = sorteio.uniform(0.1, 0.9)
        canal = sorteio.choice("SH")
        for mes in range(47):  # de janeiro de 2023 a novembro de 2026
            dia = date(2023 + mes // 12, mes % 12 + 1, sorteio.randint(1, 28))
            if dia < adesao or sorteio.random() > frequencia:
                continue
            valor = f"{sorteio.lognormvariate(6, 1):.2f}".replace(".", ",")
            compra = operacao(
                codigo, f"{dia:%d/%m/%Y}", titulo, vencimento,
                valor_titulo="910,00", valor_operacao=valor, canal=canal,
            )  # fmt: skip
            operacoes[str(dia.year)].append(compra)
            if sorteio.random() < 0.1:
                venda = [*compra[:5], "900,00", "50,00", "V", canal]
                operacoes[str(dia.year)].append(venda)
            if sorteio.random() < 0.08:
                break
    # A cobertura precisa chegar ao fim do alvo do teste.
    operacoes["2026"].append(operacao(codigos_na_amostra(1)[0], "30/11/2026"))
    return operacoes, cadastro
