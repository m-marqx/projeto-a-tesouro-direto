import pytest

from projeto_a.amostra import bucket, na_amostra, validar_pct


def test_buckets_de_referencia() -> None:
    assert {c: bucket(c) for c in ("3", "11", "6", "2317")} == {
        "3": 45,
        "11": 6,
        "6": 1234,
        "2317": 9009,
    }


def test_na_amostra_compara_o_bucket_com_100_vezes_pct() -> None:
    assert na_amostra("3", 10)
    assert not na_amostra("6", 10)
    assert na_amostra("6", 20)
    assert not na_amostra("2317", 20)
    # Limite estrito com 10%: o bucket 999 entra e o 1000 fica fora.
    assert (bucket("24384"), bucket("12974")) == (999, 1000)
    assert na_amostra("24384", 10)
    assert not na_amostra("12974", 10)


def test_amostra_de_10_contida_na_de_20() -> None:
    codigos = [str(i) for i in range(10_000)]
    amostra_10 = {c for c in codigos if na_amostra(c, 10)}
    amostra_20 = {c for c in codigos if na_amostra(c, 20)}
    assert amostra_10
    assert amostra_10 < amostra_20


def test_validar_pct_aceita_so_de_1_a_100() -> None:
    assert (validar_pct(1), validar_pct(100)) == (1, 100)
    for invalido in (0, 101):
        with pytest.raises(ValueError, match="1 a 100"):
            validar_pct(invalido)
