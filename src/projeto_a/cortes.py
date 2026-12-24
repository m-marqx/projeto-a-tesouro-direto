"""Calendário dos cortes e das janelas, calculado num lugar só (AD-004)."""

from calendar import monthrange
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Connection, text

from projeto_a.config import ANOS_OPERACOES
from projeto_a.db import CargaError, executar_sql
from projeto_a.versoes import exigir_versao

MIN_MESES_VENCIMENTOS = 12
MAX_MESES_VENCIMENTOS = 17


class CoberturaInsuficiente(Exception):
    """As operações carregadas não cobrem as janelas dos cortes."""


@dataclass(frozen=True)
class Corte:
    """Os inícios de janela são exclusive; `data` e `fim_alvo` são inclusive."""

    data: date
    papel: str
    inicio_3m: date
    inicio_6m: date
    inicio_12m: date
    inicio_vencimentos: date
    meses_historico_vencimentos: int
    fim_alvo: date


def fim_do_mes(d: date, meses: int) -> date:
    """Último dia do mês de `d` deslocado de `meses`."""
    ano, mes = divmod(d.year * 12 + d.month - 1 + meses, 12)
    return date(ano, mes + 1, monthrange(ano, mes + 1)[1])


INICIO_OPERACOES = date(min(ANOS_OPERACOES), 1, 1)


def montar_cortes(
    corte_teste: date,
    n_treino: int = 3,
    passo_meses: int = 6,
    meses_alvo: int = 6,
    inicio_cobertura: date = INICIO_OPERACOES,
) -> tuple[Corte, ...]:
    """Cortes em ordem de data. O histórico de vencimentos é o maior coberto em todos eles."""
    papeis = ["treino"] * n_treino + ["validacao", "teste"]
    datas = [fim_do_mes(corte_teste, -passo_meses * i) for i in reversed(range(len(papeis)))]

    def inicio_inclusivo(meses: int) -> date:
        # O primeiro corte tem o histórico mais antigo: se ele está coberto, todos estão.
        return fim_do_mes(datas[0], -meses) + timedelta(days=1)

    m = next(
        (
            meses
            for meses in range(MAX_MESES_VENCIMENTOS, MIN_MESES_VENCIMENTOS - 1, -1)
            if inicio_inclusivo(meses) >= inicio_cobertura
        ),
        None,
    )
    if m is None:
        raise CoberturaInsuficiente(
            f"O histórico de {MIN_MESES_VENCIMENTOS} meses do corte {datas[0]} exige operações "
            f"desde {inicio_inclusivo(MIN_MESES_VENCIMENTOS)}; a cobertura começa em "
            f"{inicio_cobertura}."
        )
    return tuple(
        Corte(
            data=data,
            papel=papel,
            inicio_3m=fim_do_mes(data, -3),
            inicio_6m=fim_do_mes(data, -6),
            inicio_12m=fim_do_mes(data, -12),
            inicio_vencimentos=fim_do_mes(data, -m),
            meses_historico_vencimentos=m,
            fim_alvo=fim_do_mes(data, meses_alvo),
        )
        for data, papel in zip(datas, papeis, strict=True)
    )


# O alvo termina em junho de 2026: a fonte não tem nenhuma operação em julho de 2026 (AD-004).
CORTE_TESTE = date(2025, 12, 31)
CORTES = montar_cortes(CORTE_TESTE)


def ler_metadados(conn: Connection, etapa: str) -> dict[str, Any] | None:
    """Conteúdo de `etapa` em `metadados_pipeline`, ou None se ela não foi concluída."""
    if conn.scalar(text("SELECT to_regclass('metadados_pipeline')")) is None:
        return None
    return conn.scalar(
        text("SELECT conteudo FROM metadados_pipeline WHERE etapa = :etapa"), {"etapa": etapa}
    )


def exigir_carga_atual(conn: Connection) -> dict[str, Any]:
    """Metadados de uma carga feita pelo código atual que cobre todas as janelas de `CORTES`."""
    carga = ler_metadados(conn, "carga")
    if carga is None:
        raise CargaError("Não há carga concluída no banco: rode `python -m projeto_a carregar`.")
    exigir_versao("carga", carga.get("versao_carga"))
    _conferir_cobertura(carga)
    return carga


def _conferir_cobertura(carga: Mapping[str, Any]) -> None:
    # J_m começa junto com J_12 ou antes dela: conferir J_m confere as duas.
    inicio_exigido = min(c.inicio_vencimentos for c in CORTES) + timedelta(days=1)
    fim_exigido = max(c.fim_alvo for c in CORTES)
    inicio, fim = carga.get("inicio_cobertura"), carga.get("fim_cobertura")
    if (
        not inicio
        or not fim
        or date.fromisoformat(inicio) > inicio_exigido
        or date.fromisoformat(fim) < fim_exigido
    ):
        raise CoberturaInsuficiente(
            f"A carga cobre de {inicio or 'data ausente'} a {fim or 'data ausente'}; os cortes "
            f"exigem de {inicio_exigido} a {fim_exigido}. Refazer a carga ou mudar CORTE_TESTE "
            "(AD-004)."
        )


def gravar_cortes(conn: Connection) -> None:
    """Troca o conteúdo da tabela `cortes` por `CORTES`, depois de conferir a carga."""
    exigir_carga_atual(conn)
    executar_sql(conn, "100_cortes.sql")
    conn.execute(text("DELETE FROM cortes"))
    conn.execute(
        text(
            "INSERT INTO cortes VALUES (:data, :papel, :inicio_3m, :inicio_6m, :inicio_12m,"
            " :inicio_vencimentos, :meses_historico_vencimentos, :fim_alvo)"
        ),
        [asdict(corte) for corte in CORTES],
    )
