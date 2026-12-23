"""Gerador de ZIPs sintéticos no formato do Tesouro Transparente. Nenhum dado é real."""

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from projeto_a.amostra import na_amostra
from projeto_a.config import DATASET_CADASTRO, DATASET_OPERACOES
from projeto_a.db import CABECALHO_INVESTIDORES, CABECALHO_OPERACOES
from projeto_a.download import MANIFEST, ItemManifest, gravar_manifest, sha256_arquivo

Linha = list[str]
Lote = dict[str, list[Linha]]


def operacao(
    codigo: str = "3",
    data: str = "13/05/2026",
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
    """Quatro anos que passam em todas as checagens: 120 pares C/V e cobertura até 2026-11-30."""
    codigos = codigos_na_amostra(120)
    pares = []
    for i, codigo in enumerate(codigos):
        dia = f"{date(2023, 1, 2) + timedelta(days=i):%d/%m/%Y}"
        pares += [
            operacao(codigo, dia, valor_titulo="910,00", tipo="C"),
            operacao(codigo, dia, valor_titulo="900,00", tipo="V"),
        ]
    return {
        "2023": pares,
        "2024": [operacao(c, "15/03/2024", "Tesouro IPCA+") for c in codigos],
        "2025": [operacao(c, "15/03/2025", "Tesouro Selic", valor_titulo="0,00") for c in codigos],
        "2026": [operacao(c, "30/11/2026", "Tesouro RendA+ Aposentadoria Extra") for c in codigos],
    }


def cadastro_padrao() -> Lote:
    """Um arquivo por período, com todos os códigos de `operacoes_padrao` cadastrados."""
    periodos = ["até 2017", *(f"de {ano}" for ano in range(2018, 2027))]
    lote: Lote = {periodo: [] for periodo in periodos}
    for i, codigo in enumerate(codigos_na_amostra(120)):
        ano = 2017 + i % len(periodos)
        lote[periodos[i % len(periodos)]].append(investidor(codigo, f"10/02/{ano}"))
    return lote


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
    """Operações e cadastro dos 6 investidores do corte 2024-05-31, um por caso da spec.

    O alvo desse corte cobre (2024-05-31, 2024-11-30].
    """
    operacoes = [
        operacao("no_corte", "31/05/2024"),
        operacao("dia_seguinte", "31/05/2024"),
        operacao("dia_seguinte", "01/06/2024"),
        operacao("fim_do_alvo", "31/05/2024"),
        operacao("fim_do_alvo", "30/11/2024"),
        operacao("depois_do_alvo", "31/05/2024"),
        operacao("depois_do_alvo", "01/12/2024"),
        operacao("sem_cadastro", "31/05/2024"),
        operacao("pj", "31/05/2024"),
    ]
    cadastro = [
        investidor(codigo)
        for codigo in ("no_corte", "dia_seguinte", "fim_do_alvo", "depois_do_alvo")
    ]
    return operacoes, [*cadastro, empresa("pj")]
