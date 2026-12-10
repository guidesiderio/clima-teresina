import argparse

import pytest

from clima_teresina.cli import _intervalo_anos


def test_intervalo_de_anos():
    assert _intervalo_anos("2004-2006") == [2004, 2005, 2006]
    assert _intervalo_anos("2023,2025") == [2023, 2025]


@pytest.mark.parametrize("texto", ["2026-2004", "abc", "2020-"])
def test_intervalo_invalido(texto):
    with pytest.raises(argparse.ArgumentTypeError):
        _intervalo_anos(texto)
