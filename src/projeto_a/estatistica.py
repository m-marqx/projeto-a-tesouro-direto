"""Teste de duas proporções com tamanho de efeito (AD-009)."""

import math
from statistics import NormalDist


def two_proportion_test(
    x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05
) -> dict[str, float]:
    """Compara p1 = x1/n1 com p2 = x2/n2. Diferença e IC em pontos percentuais, p bilateral.

    O IC é o de Wald, com variâncias separadas; o z usa a proporção combinada.
    """
    if n1 == 0 or n2 == 0:
        chaves = ("p1", "p2", "diff_pp", "ci_low_pp", "ci_high_pp", "z", "p_value", "cohen_h")
        return dict.fromkeys(chaves, math.nan)
    p1, p2 = x1 / n1, x2 / n2
    diferenca = p1 - p2
    margem = NormalDist().inv_cdf(1 - alpha / 2) * math.sqrt(
        p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2
    )
    combinada = (x1 + x2) / (n1 + n2)
    erro_padrao = math.sqrt(combinada * (1 - combinada) * (1 / n1 + 1 / n2))
    # Erro padrão 0 só ocorre com as duas proporções iguais a 0 ou a 1.
    z = diferenca / erro_padrao if erro_padrao else 0.0
    return {
        "p1": p1,
        "p2": p2,
        "diff_pp": 100 * diferenca,
        "ci_low_pp": 100 * (diferenca - margem),
        "ci_high_pp": 100 * (diferenca + margem),
        "z": z,
        "p_value": math.erfc(abs(z) / math.sqrt(2)),
        "cohen_h": 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2)),
    }
