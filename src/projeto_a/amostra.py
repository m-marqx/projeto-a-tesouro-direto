"""Amostra estável de investidores por hash do código (AD-007)."""

from hashlib import md5

from projeto_a.config import SAL_AMOSTRA


def bucket(codigo: str) -> int:
    return int(md5(f"{SAL_AMOSTRA}:{codigo}".encode()).hexdigest()[:8], 16) % 10000


def na_amostra(codigo: str, pct: int) -> bool:
    return bucket(codigo) < 100 * pct


def validar_pct(pct: int) -> int:
    if not 1 <= pct <= 100:
        raise ValueError(f"pct deve estar de 1 a 100, recebido {pct}")
    return pct
