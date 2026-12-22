"""O gerador sintético segue o formato de origem e o manifest de ING-04 (T7)."""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from projeto_a.download import ler_manifest
from tests.fixtures.sintetico import gravar_lote, operacoes_padrao

CABECALHOS = {
    "investidorestesourodireto": (
        "Codigo do Investidor;Data de Adesao;Estado Civil;Genero;Profissao;Idade;"
        "UF do Investidor;Cidade do Investidor;Pais do Investidor;Situacao da Conta;"
        "Operou 12 Meses"
    ),
    "operacoestesourodireto": (
        "Codigo do Investidor;Data da Operacao;Tipo Titulo;Vencimento do Titulo;Quantidade;"
        "Valor do Titulo;Valor da Operacao;Tipo da Operacao;Canal da Operacao"
    ),
}


def test_lote_tem_cabecalhos_exatos_e_manifest_com_sha256(tmp_path: Path) -> None:
    itens = gravar_lote(tmp_path)
    assert len(itens) == 14
    for item in itens:
        arquivo = tmp_path / item.url.rsplit("/", 1)[-1]
        assert item.sha256 == sha256(arquivo.read_bytes()).hexdigest()
        base = arquivo.name[: arquivo.name.index("direto") + len("direto")]
        with ZipFile(arquivo) as pacote:
            (membro,) = pacote.namelist()
            assert pacote.read(membro).decode("utf-8").splitlines()[0] == CABECALHOS[base]
    assert sorted(ler_manifest(tmp_path / "manifest.json"), key=str) == sorted(itens, key=str)
    assert set(json.loads((tmp_path / "manifest.json").read_bytes())[0]) == {
        "dataset",
        "id",
        "nome",
        "url",
        "size",
        "last_modified",
        "sha256",
    }


def test_variantes_sem_manifest_com_ano_ausente_e_hash_invalido(tmp_path: Path) -> None:
    gravar_lote(tmp_path / "a", com_manifest=False)
    assert not (tmp_path / "a" / "manifest.json").exists()

    sem_2025 = {ano: linhas for ano, linhas in operacoes_padrao().items() if ano != "2025"}
    itens = gravar_lote(tmp_path / "b", operacoes=sem_2025)
    assert not any(i.nome == "Operações do Tesouro Direto de 2025" for i in itens)

    invalido = "operacoestesourodireto2024.zip"
    itens = gravar_lote(tmp_path / "c", hash_invalido=invalido)
    assert [i.url.rsplit("/", 1)[-1] for i in itens if i.sha256 == "0" * 64] == [invalido]
