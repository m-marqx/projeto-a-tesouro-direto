"""Supressão de métricas de grupos pequenos de investidores (AD-008)."""

MIN_GRUPO = 100


def suprimir_grupo(n_investidores: int) -> bool:
    return n_investidores < MIN_GRUPO
