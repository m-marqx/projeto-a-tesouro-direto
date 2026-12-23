import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score

from projeto_a.avaliacao import group_audit

METRICAS = ["taxa_base", "prob_media", "diferenca", "pr_auc", "recall_top20", "taxa_selecao_top20"]


def auditar(
    partes: dict[str | None, tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> pd.DataFrame:
    """Audita uma dimensão a partir de (y, prob, selecionado) por grupo, indexada pelo grupo."""
    y, prob, selecionado = (np.concatenate(c) for c in zip(*partes.values(), strict=True))
    grupos = pd.DataFrame(
        {"regiao": [g for g, (alvos, _, _) in partes.items() for _ in alvos]}, dtype=object
    )
    return group_audit(y, prob, prob, selecionado, grupos).set_index("grupo")


def parte(n: int, positivos: int, selecionados: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Positivos primeiro, seleção a partir do início e probabilidade igual à taxa do grupo."""
    posicao = np.arange(n)
    return (posicao < positivos).astype(int), np.full(n, positivos / n), posicao < selecionados


def test_grupo_com_menos_de_100_sai_so_com_o_nome() -> None:
    # Os 149 sem taxa publicada passam de 99: o grupo de 100 sai completo.
    partes = {"99": parte(99, 50, 20), "50": parte(50, 25, 10), "100": parte(100, 50, 20)}
    resultado = auditar(partes)
    assert resultado["suprimido"].to_dict() == {"99": True, "50": True, "100": False}
    assert resultado.loc["99", "dimensao"] == "regiao"
    assert resultado.loc["99"].drop(["dimensao", "suprimido"]).isna().all()
    assert resultado.loc["100"].notna().all()


def test_grupo_com_poucos_positivos_mostra_so_as_contagens() -> None:
    resultado = auditar(
        {
            "15": parte(200, 15, 40),
            "19": parte(200, 19, 40),
            "20": parte(200, 20, 40),
            "so_negativos": parte(200, 0, 40),
        }
    )
    assert resultado["suprimido"].tolist() == [False] * 4
    assert resultado["n"].tolist() == [200] * 4
    assert resultado["positivos"].to_dict() == {"15": 15, "19": 19, "20": 20, "so_negativos": 0}
    vazias = [*METRICAS, "relevante"]
    assert resultado.loc[["15", "19", "so_negativos"], vazias].isna().all(axis=None)
    assert resultado.loc["20", vazias].notna().all()


def test_metricas_do_grupo_e_o_recall_global() -> None:
    # Norte: recall 30/50. Sul: 10/50. Sem região: 60/100, só no global (100/200 = 0,5).
    y, prob, selecionado = parte(200, 50, 30)
    resultado = auditar(
        {
            "Norte": (y, prob + 0.04, selecionado),
            "Sul": parte(100, 50, 10),
            None: parte(150, 100, 60),
        }
    )
    assert resultado.index.tolist() == ["Norte", "Sul"]
    assert resultado.loc["Norte", ["n", "positivos"]].tolist() == [200, 50]
    assert resultado.loc["Norte", METRICAS].tolist() == pytest.approx(
        [0.25, 0.29, 0.04, 0.25, 0.6, 0.15]
    )
    assert resultado["relevante"].tolist() == [True, True]


def test_grupo_com_escore_de_ruido_e_relevante_e_grupo_igual_ao_global_nao() -> None:
    # No grupo bom o escore separa as classes. No ruim é sorteado, com a mesma média.
    rng = np.random.default_rng(0)
    y = np.repeat([1, 0], 1000)
    bom, ruido = np.where(y == 1, 0.8, 0.2), rng.permutation(np.repeat([0.8, 0.2], 1000))
    resultado = auditar({"bom": (y, bom, bom > 0.5), "ruido": (y, ruido, ruido > 0.5)})
    assert resultado["relevante"].to_dict() == {"bom": True, "ruido": True}
    assert resultado.loc["ruido", "diferenca"] == pytest.approx(0, abs=1e-12)
    assert resultado.loc["ruido", "pr_auc"] < 0.6 < resultado.loc["bom", "pr_auc"]

    iguais = auditar({"a": (y, bom, bom > 0.5), "b": (y, bom, bom > 0.5)})
    assert iguais["relevante"].tolist() == [False, False]


@pytest.mark.parametrize(
    ("desvio", "selecionados", "esperado"),
    [(0.06, 50, True), (-0.06, 50, True), (0.04, 50, False), (0, 40, True), (0, 48, False)],
)
def test_relevante_por_calibracao_ou_por_recall(
    desvio: float, selecionados: int, esperado: bool
) -> None:
    # O grupo grande fixa o recall global perto de 0,5.
    y, prob, selecionado = parte(200, 100, selecionados)
    resultado = auditar({"grande": parte(20000, 10000, 5000), "x": (y, prob + desvio, selecionado)})
    assert resultado.loc["x", "relevante"] == esperado


def test_pr_auc_usa_o_ranking_e_cada_coluna_e_uma_dimensao() -> None:
    rng = np.random.default_rng(1)
    y, dias = rng.integers(0, 2, 200), rng.permutation(200)
    grupos = pd.DataFrame(
        {"genero": ["M", "F"] * 100, "regiao": ["Sul"] * 200}, index=range(5, 205)
    )

    resultado = group_audit(y, dias, np.full(200, 0.5), dias > 160, grupos)

    assert resultado[["dimensao", "grupo"]].to_numpy().tolist() == [
        ["genero", "F"],
        ["genero", "M"],
        ["regiao", "Sul"],
    ]
    assert resultado["n"].tolist() == [100, 100, 200]
    assert resultado.loc[2, "pr_auc"] == pytest.approx(average_precision_score(y, dias))


# Resto de 1 a 99 investidores sem taxa publicada (AD-014)


def parte_com_ruido(n: int, positivos: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Escore com ruído, para as taxas do grupo terem muitas casas."""
    rng = np.random.default_rng(n + positivos)
    y = rng.permutation((np.arange(n) < positivos).astype(int))
    prob = 0.3 * y + rng.uniform(0, 0.7, n)
    return y, prob, prob > 0.6


def casas_publicadas(resultado: pd.DataFrame) -> int | None:
    """2 ou 3, conforme os valores das taxas; `None` se todas estão vazias."""
    taxas = resultado[METRICAS].astype(float)
    if taxas.isna().all(axis=None):
        return None
    return next(casas for casas in (2, 3, 6) if taxas.round(casas).equals(taxas))


def atacar(resultado: pd.DataFrame, coluna: str, total: int) -> tuple[int, int]:
    """Menor e maior contagem do resto que a taxa de `coluna` e o total publicado admitem.

    O atacante conhece as regras: com taxa, um grupo tem 20 positivos ou mais; com n e sem taxa,
    tem de 0 a 19. Dos selecionados de um grupo sem taxa ele não sabe nada.
    """
    menor = maior = total
    casas = casas_publicadas(resultado)
    for n, taxa in resultado.loc[resultado["n"].notna(), ["n", coluna]].to_numpy(float):
        possiveis = np.arange(n + 1)
        if coluna == "taxa_base":
            possiveis = possiveis[:20] if np.isnan(taxa) else possiveis[20:]
        if not np.isnan(taxa):
            possiveis = possiveis[np.round(possiveis / n, casas) == taxa]
        menor, maior = menor - possiveis.max(), maior - possiveis.min()
    return int(menor), int(maior)


def atacar_probabilidade(resultado: pd.DataFrame, total: float) -> tuple[float, float]:
    """Menor e maior soma das probabilidades do resto, com a média do corte de `calibracao.csv`."""
    menor = maior = total
    meia = 0.5 / 10 ** casas_publicadas(resultado)
    for n, media in resultado.loc[resultado["n"].notna(), ["n", "prob_media"]].to_numpy(float):
        # Sem taxa publicada, a média do grupo pode ser qualquer uma de 0 a 1.
        limites = (0, 1) if np.isnan(media) else np.clip([media - meia, media + meia], 0, 1)
        menor, maior = menor - n * limites[1], maior - n * limites[0]
    return menor, maior


def resto_escondido(
    resultado: pd.DataFrame, partes: dict[str | None, tuple[np.ndarray, ...]], resto: int
) -> bool:
    """O ataque não limita os positivos, os selecionados nem a probabilidade média do resto."""
    totais = {
        "taxa_base": sum(y.sum() for y, _, _ in partes.values()),
        "taxa_selecao_top20": sum(selecionado.sum() for _, _, selecionado in partes.values()),
    }
    intervalos = [atacar(resultado, coluna, total) for coluna, total in totais.items()]
    soma = sum(prob.sum() for _, prob, _ in partes.values())
    intervalos.append(atacar_probabilidade(resultado, soma))
    return all(menor <= 0 and maior >= resto for menor, maior in intervalos)


@pytest.mark.parametrize(
    ("grupos", "oculto", "casas"),
    [
        # Grupos grandes: três casas bastam, seja qual for o alvo do resto.
        ([(125_000, 77_123), (80_000, 50_321), (45_000, 27_011)], (38, 0), 3),
        ([(125_000, 77_123), (80_000, 50_321), (45_000, 27_011)], (38, 38), 3),
        # 0,0005 x 250.000 = 125 passa de 38, mas os arredondamentos vão todos para o mesmo lado:
        # com três casas o resto teria no mínimo 35 (ou no máximo 3) positivos.
        ([(125_000, 77_561), (125_000, 77_561)], (38, 38), 2),
        ([(125_000, 77_439), (125_000, 77_439)], (38, 0), 2),
        # Três casas dão poucos positivos de incerteza em grupos médios; duas bastam.
        ([(5_000, 2_500), (5_000, 3_000)], (38, 20), 2),
        # Em grupos pequenos nem duas casas escondem o resto.
        ([(300, 100), (300, 200)], (40, 10), None),
        ([(300, 100), (300, 200)], (99, 50), None),
        ([(300, 100), (300, 200)], (1, 1), 2),
        # Quem tem menos de 20 positivos também fica sem a contagem, e a incerteza dele conta.
        ([(300, 100), (400, 10)], (15, 5), 3),
    ],
)
@pytest.mark.parametrize("origem", ["suprimido", "sem_valor", "os_dois"])
def test_resto_pequeno_nao_pode_ser_deduzido(
    grupos: list[tuple[int, int]], oculto: tuple[int, int], casas: int | None, origem: str
) -> None:
    n_oculto, positivos_ocultos = oculto
    if origem == "os_dois" and n_oculto == 1:
        pytest.skip("um só investidor não se divide")
    y, prob, selecionado = parte_com_ruido(n_oculto, positivos_ocultos)
    corte = {"suprimido": n_oculto, "sem_valor": 0, "os_dois": n_oculto // 2}[origem]
    fatias = {"pequeno": slice(0, corte), None: slice(corte, None)}
    partes = {f"g{i}": parte_com_ruido(*grupo) for i, grupo in enumerate(grupos)}
    partes |= {nome: (y[f], prob[f], selecionado[f]) for nome, f in fatias.items() if len(y[f])}

    resultado = auditar(partes)

    publicados = resultado.loc[list(partes)[: len(grupos)]]
    assert publicados["n"].tolist() == [n for n, _ in grupos]
    assert resultado["positivos"].isna().all()
    assert casas_publicadas(resultado) == casas
    if casas:
        assert resto_escondido(resultado, partes, n_oculto)
    com_metricas = [positivos >= 20 for _, positivos in grupos]
    assert publicados["taxa_base"].notna().tolist() == [m and bool(casas) for m in com_metricas]
    assert publicados["relevante"].notna().tolist() == com_metricas


@pytest.mark.parametrize(
    ("grupo", "selecionados_ocultos", "casas"),
    [
        # Os positivos estão escondidos com três casas em todos os casos, menos o de 5.000, que
        # precisa de duas. A taxa de seleção é que limita os selecionados do resto.
        ((125_000, 75_000, 25_000), 20, 3),
        ((125_000, 75_000, 25_061), 38, 2),
        ((125_000, 75_000, 24_939), 0, 2),
        ((60_000, 30_000, 0), 38, 2),
        ((5_000, 2_500, 1_000), 20, 2),
        ((5_000, 2_500, 1_024), 38, None),
        ((5_000, 2_500, 976), 0, None),
    ],
)
def test_selecionados_do_resto_tambem_nao_podem_ser_deduzidos(
    grupo: tuple[int, int, int], selecionados_ocultos: int, casas: int | None
) -> None:
    partes = {
        "a": parte(*grupo),
        "b": parte(*grupo),
        "pequeno": parte(38, 20, selecionados_ocultos),
    }
    resultado = auditar(partes)
    assert casas_publicadas(resultado) == casas
    assert resultado["positivos"].isna().all()
    if casas:
        assert resto_escondido(resultado, partes, 38)


@pytest.mark.parametrize(
    ("n", "prob", "prob_oculta", "casas"),
    [
        (125_000, 0.6, 0.5, 3),
        # Arredondamentos para o mesmo lado: com três casas, a soma do resto teria limite.
        (125_000, 0.60049, 0.5, 2),
        (125_000, 0.59951, 0.5, 2),
        (5_000, 0.6, 0.5, 2),
        (5_000, 0.6049, 0.5, None),
        (5_000, 0.5951, 0.5, None),
        # Nenhuma média passa de 1 nem é negativa, o que corta o intervalo do arredondamento.
        (125_000, 0.9999, 0.9, None),
        (125_000, 0.0001, 0.1, None),
    ],
)
def test_probabilidade_media_do_resto_tambem_nao_pode_ser_deduzida(
    n: int, prob: float, prob_oculta: float, casas: int | None
) -> None:
    # Positivos e selecionados exatos em uma casa: só a probabilidade muda a precisão.
    y, _, selecionado = parte(n, 6 * n // 10, 2 * n // 10)
    ocultos = parte(38, 20, 20)
    partes = {
        "a": (y, np.full(n, prob), selecionado),
        "b": (y, np.full(n, prob), selecionado),
        "pequeno": (ocultos[0], np.full(38, prob_oculta), ocultos[2]),
    }
    resultado = auditar(partes)
    taxas = resultado.loc[["a", "b"], "taxa_base"]
    assert taxas.isna().all() if casas is None else taxas.tolist() == [0.6, 0.6]
    if casas:
        assert resultado["prob_media"].tolist()[:2] == [round(prob, casas)] * 2
        assert resto_escondido(resultado, partes, 38)


def test_probabilidade_do_resto_com_pessoas_sem_valor_e_grupo_so_com_contagem() -> None:
    n = 125_000
    y, _, selecionado = parte(n, 75_000, 25_000)
    ocultos = parte(38, 20, 20)
    # As pessoas sem valor na dimensão entram no total do corte, como em `calibracao.csv`.
    partes = {
        "a": (y, np.full(n, 0.60049), selecionado),
        "b": (y, np.full(n, 0.60049), selecionado),
        None: (ocultos[0], np.full(38, 0.5), ocultos[2]),
    }
    resultado = auditar(partes)
    assert resultado["prob_media"].tolist() == [0.6, 0.6]
    assert resto_escondido(resultado, partes, 38)

    # Um grupo com n e sem taxa só abaixa o mínimo do resto. O máximo continua curto.
    partes["a"] = partes["b"] = (y, np.full(n, 0.59951), selecionado)
    partes["poucos"] = (parte(200, 10, 40)[0], np.zeros(200), parte(200, 10, 40)[2])
    resultado = auditar(partes)
    assert casas_publicadas(resultado.loc[["a", "b"]]) == 2
    assert np.isnan(resultado.loc["poucos", "prob_media"])
    assert resto_escondido(resultado, partes, 38)


def test_minimo_de_20_positivos_tambem_limita_o_resto() -> None:
    # A taxa 0,01 admite de 11 a 29 positivos, mas quem tem taxa publicada tem 20 ou mais: o resto
    # teria no máximo 5 dos 12. Os selecionados, sozinhos, passariam com duas casas.
    resultado = auditar({"a": parte(2_000, 20, 400), None: parte(12, 5, 6)})
    assert casas_publicadas(resultado) is None


def test_resto_pequeno_em_dimensoes_sorteadas() -> None:
    rng = np.random.default_rng(42)
    vistas = set()
    for _ in range(150):
        tamanhos = rng.integers(100, 20_000, rng.integers(1, 5))
        partes = {
            f"g{i}": parte_com_ruido(n, rng.integers(0, n + 1)) for i, n in enumerate(tamanhos)
        }
        n_oculto = rng.integers(1, 100)
        partes["pequeno"] = parte_com_ruido(n_oculto, rng.integers(0, n_oculto + 1))
        resultado = auditar(partes)
        casas = casas_publicadas(resultado)
        vistas.add(casas)
        assert resultado["positivos"].isna().all()
        if casas:
            assert resto_escondido(resultado, partes, n_oculto)
    assert vistas == {2, 3, None}


@pytest.mark.parametrize(
    ("sem_valor", "protege"), [(0, False), (1, True), (99, True), (100, False)]
)
def test_regra_do_resto_vale_de_1_a_99(sem_valor: int, protege: bool) -> None:
    partes = {"a": parte_com_ruido(90_000, 40_123), "b": parte_com_ruido(70_000, 30_011)}
    if sem_valor:
        partes[None] = parte_com_ruido(sem_valor, sem_valor // 2)
    resultado = auditar(partes)
    if protege:
        assert resultado["positivos"].isna().all()
        assert casas_publicadas(resultado) in (2, 3)
    else:
        assert resultado["positivos"].tolist() == [40_123, 30_011]
        assert resultado["taxa_base"].tolist() == [40_123 / 90_000, 30_011 / 70_000]
        assert casas_publicadas(resultado.astype({"taxa_base": float}).round(6)) == 6


def test_relevante_usa_o_valor_exato_e_a_diferenca_os_arredondados() -> None:
    y, _, selecionado = parte(100_000, 30_010, 20_000)
    resultado = auditar(
        {
            # Diferenças exatas: 0,0503, 0,0498 e 0,0502. As duas primeiras saem como 0,050 e a
            # última como 0,051, a dos valores publicados.
            "acima": (y, np.full(100_000, 0.3504), selecionado),
            "abaixo": (y, np.full(100_000, 0.3499), selecionado),
            "outro": (parte(100_000, 30_040, 0)[0], np.full(100_000, 0.3506), selecionado),
            None: parte(38, 20, 8),
        }
    )
    assert resultado["relevante"].to_dict() == {"abaixo": False, "acima": True, "outro": True}
    assert resultado["taxa_base"].tolist() == [0.3, 0.3, 0.3]
    assert resultado["prob_media"].tolist() == [0.35, 0.35, 0.351]
    assert resultado["diferenca"].tolist() == [0.05, 0.05, 0.051]


def test_desvio_igual_a_tolerancia_nao_e_relevante() -> None:
    # 0,28 - 0,23 passa de 0,05 no ponto flutuante.
    y, _, selecionado = parte(100, 23, 20)
    resultado = auditar({"a": (y, np.full(100, 0.28), selecionado)})
    assert resultado["diferenca"].tolist() == pytest.approx([0.05])
    assert resultado["relevante"].tolist() == [False]
    acima = auditar({"a": (y, np.full(100, 0.28001), selecionado)})
    assert acima["relevante"].tolist() == [True]


def test_recall_a_5_pontos_do_global_nao_e_relevante() -> None:
    # Recall de 0,28 e 0,18 contra 0,23 no corte inteiro.
    resultado = auditar({"a": parte(200, 100, 28), "b": parte(200, 100, 18)})
    assert resultado["recall_top20"].tolist() == [0.28, 0.18]
    assert resultado["relevante"].tolist() == [False, False]


def test_dimensao_sem_resto_pequeno_nao_muda() -> None:
    y, prob, selecionado = parte_com_ruido(60_038, 25_001)
    grupos = pd.DataFrame(
        {
            "genero": np.repeat(["F", "M"], [30_000, 30_038]),
            "regiao": np.repeat(["Sul", "pequena"], [60_000, 38]),
        }
    )
    resultado = group_audit(y, prob, prob, selecionado, grupos).set_index("grupo")
    assert resultado.loc[["F", "M"], "positivos"].sum() == 25_001
    assert resultado.loc["F", "taxa_base"] == y[:30_000].mean()
    assert resultado.loc[["Sul", "pequena"], "positivos"].isna().all()
    # 0,0005 x 60.000 = 30 não cobre os 38 da outra região: saem duas casas.
    assert resultado.loc["Sul", "taxa_base"] == round(y[:60_000].mean(), 2)
